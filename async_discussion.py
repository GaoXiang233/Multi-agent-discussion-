import asyncio
import json
from datetime import datetime
from typing import Optional, Dict, Any, Callable
from models import DiscussionSession, DiscussionRound, AgentConfig
from api_client import ModelManager
from discussion_logic import DiscussionLogic
from proposal_storage import ProposalStorage
from judge_evaluator import JudgeEvaluator
from config import logger, Config


class AsyncDiscussionManager:
    def __init__(self, on_progress_callback: Optional[Callable] = None):
        self.model_manager = ModelManager()
        self.discussion_logic = DiscussionLogic(self.model_manager)
        self.judge_evaluator = JudgeEvaluator(self.model_manager)
        self.on_progress = on_progress_callback
        self.session: Optional[DiscussionSession] = None
        self.proposal_storage: Optional[ProposalStorage] = None
        self.is_running = False
        self._task: Optional[asyncio.Task] = None
        
    def _emit_progress(self, event_type: str, data: Dict[str, Any]):
        if self.on_progress:
            self.on_progress({
                "type": event_type,
                "timestamp": datetime.now().isoformat(),
                "data": data
            })
        
        try:
            log_data = json.dumps(data, ensure_ascii=False, default=str)
        except (UnicodeEncodeError, TypeError):
            try:
                log_data = json.dumps(data, ensure_ascii=True, default=str)
            except:
                log_data = str(data)
        
        try:
            logger.info(f"[Progress] {event_type}: {log_data}")
        except UnicodeEncodeError:
            try:
                safe_log = log_data.encode('ascii', errors='replace').decode('ascii')
                logger.info(f"[Progress] {event_type}: {safe_log}")
            except:
                pass
    
    async def start_discussion(self, problem: str, max_rounds: int = None) -> Dict[str, Any]:
        if max_rounds is None:
            max_rounds = Config.MAX_ROUNDS
            
        self.is_running = True
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_file = f"{Config.OUTPUT_DIR}/discussion_session_{timestamp}.json"
            self.proposal_storage = ProposalStorage(session_file)
            
            self._emit_progress("session_start", {
                "problem": problem,
                "max_rounds": max_rounds,
                "session_file": session_file
            })
            
            agents = list(self.model_manager.agents.values())
            self.session = DiscussionSession(problem, agents)
            self.session.max_rounds = max_rounds
            
            self._emit_progress("round_start", {
                "round_num": 1,
                "phase": "initial_proposals",
                "message": "第一轮讨论开始：智能体A和B分别生成初始方案"
            })
            
            first_round = await self._run_first_round(problem)
            self.session.add_round(first_round)
            self.proposal_storage.save_proposal(first_round)
            
            self._emit_progress("round_complete", {
                "round_num": 1,
                "phase": "initial_proposals",
                "proposals": {
                    "A": first_round.agents_proposals.get("A", "")[:500] + "..." if len(first_round.agents_proposals.get("A", "")) > 500 else first_round.agents_proposals.get("A", ""),
                    "B": first_round.agents_proposals.get("B", "")[:500] + "..." if len(first_round.agents_proposals.get("B", "")) > 500 else first_round.agents_proposals.get("B", "")
                }
            })
            
            for round_num in range(2, max_rounds + 1):
                if not self.is_running:
                    self._emit_progress("discussion_stopped", {"message": "讨论已手动停止"})
                    break
                
                self._emit_progress("round_start", {
                    "round_num": round_num,
                    "phase": "integration",
                    "message": f"第{round_num}轮讨论开始：智能体互相整合方案"
                })
                
                previous_round = self.session.rounds[-1]
                current_round = await self._run_subsequent_round(previous_round)
                
                self._emit_progress("judge_start", {
                    "round_num": round_num,
                    "message": "裁判开始评估方案"
                })
                
                best_solution, score, reason = self.judge_evaluator.evaluate_proposals(current_round)
                
                self._emit_progress("judge_complete", {
                    "round_num": round_num,
                    "a_score": current_round.a_score,
                    "b_score": current_round.b_score,
                    "best_score": score,
                    "reason": reason,
                    "judge_evaluation": current_round.judge_evaluation
                })
                
                self.session.add_round(current_round)
                self.proposal_storage.save_proposal(current_round)
                
                self._emit_progress("round_complete", {
                    "round_num": round_num,
                    "phase": "complete",
                    "proposals": {
                        "A": current_round.agents_proposals.get("A", "")[:300] + "..." if len(current_round.agents_proposals.get("A", "")) > 300 else current_round.agents_proposals.get("A", ""),
                        "B": current_round.agents_proposals.get("B", "")[:300] + "..." if len(current_round.agents_proposals.get("B", "")) > 300 else current_round.agents_proposals.get("B", "")
                    },
                    "scores": {
                        "A": current_round.a_score,
                        "B": current_round.b_score
                    }
                })
                
                if self.judge_evaluator.is_perfect_solution(current_round.judge_evaluation):
                    self._emit_progress("perfect_solution", {
                        "round_num": round_num,
                        "score": score,
                        "message": "找到完美解决方案！"
                    })
                    self.session.best_solution = best_solution
                    self.session.best_score = score
                    self.session.save_session(self.proposal_storage.session_file)
                    break
            
            if not self.session.best_solution:
                self._emit_progress("selecting_best", {
                    "message": "已达最大轮数，选择最优方案"
                })
                best_overall = await self._select_best_overall()
                self.session.best_solution = best_overall.get("solution")
                self.session.best_score = best_overall.get("score")
            
            self.session.save_session(self.proposal_storage.session_file)
            
            final_result = {
                "status": "completed",
                "problem": problem,
                "total_rounds": len(self.session.rounds),
                "best_score": self.session.best_score,
                "best_solution": self.session.best_solution,
                "session_file": self.proposal_storage.session_file,
                "rounds": [
                    {
                        "round_num": r.round_num,
                        "a_score": r.a_score,
                        "b_score": r.b_score,
                        "has_judge": r.judge_evaluation is not None
                    } for r in self.session.rounds
                ]
            }
            
            self._emit_progress("discussion_complete", final_result)
            return final_result
            
        except Exception as e:
            logger.error(f"讨论出错: {str(e)}", exc_info=True)
            self._emit_progress("error", {"message": str(e)})
            raise
        finally:
            self.is_running = False
    
    async def _run_first_round(self, problem: str) -> DiscussionRound:
        loop = asyncio.get_event_loop()
        
        self._emit_progress("agent_thinking", {
            "agent": "A",
            "message": "智能体A正在生成初始方案..."
        })
        
        round_data = await loop.run_in_executor(
            None, 
            lambda: self.discussion_logic.first_round_discussion(problem)
        )
        
        self._emit_progress("agent_response", {
            "agent": "A",
            "message": "智能体A已完成方案"
        })
        
        self._emit_progress("agent_thinking", {
            "agent": "B",
            "message": "智能体B正在生成初始方案..."
        })
        
        return round_data
    
    async def _run_subsequent_round(self, previous_round: DiscussionRound) -> DiscussionRound:
        loop = asyncio.get_event_loop()
        
        self._emit_progress("agent_thinking", {
            "agent": "A",
            "message": "智能体A正在整合B的方案..."
        })
        
        round_data = await loop.run_in_executor(
            None,
            lambda: self.discussion_logic.subsequent_round_discussion(previous_round)
        )
        
        self._emit_progress("agent_response", {
            "agent": "A",
            "message": "智能体A已完成整合"
        })
        
        self._emit_progress("agent_thinking", {
            "agent": "B",
            "message": "智能体B正在整合A的方案..."
        })
        
        return round_data
    
    async def _select_best_overall(self) -> Dict[str, Any]:
        best_score = 0
        best_solution = ""
        best_round = 0
        best_agent = ""
        
        import re
        for i in range(1, len(self.session.rounds)):
            round_data = self.session.rounds[i]
            if round_data.judge_evaluation:
                a_score_match = re.search(r"A方案评分[：:]\s*(\d+\.?\d*)", round_data.judge_evaluation)
                b_score_match = re.search(r"B方案评分[：:]\s*(\d+\.?\d*)", round_data.judge_evaluation)
                
                a_score = float(a_score_match.group(1)) if a_score_match else 0
                b_score = float(b_score_match.group(1)) if b_score_match else 0
                
                current_max = max(a_score, b_score)
                if current_max > best_score:
                    best_score = current_max
                    if a_score >= b_score:
                        best_solution = round_data.agents_proposals.get("A", "")
                        best_agent = "A"
                    else:
                        best_solution = round_data.agents_proposals.get("B", "")
                        best_agent = "B"
                    best_round = round_data.round_num
        
        return {
            "solution": best_solution,
            "score": best_score,
            "round": best_round,
            "agent": best_agent
        }
    
    def stop_discussion(self):
        self.is_running = False
        if self._task:
            self._task.cancel()
        self._emit_progress("stopped", {"message": "讨论已停止"})
    
    def get_current_session(self) -> Optional[Dict]:
        if not self.session:
            return None
        
        return {
            "problem": self.session.problem,
            "max_rounds": self.session.max_rounds,
            "current_round": len(self.session.rounds),
            "best_score": self.session.best_score,
            "rounds": [
                {
                    "round_num": r.round_num,
                    "problem": r.problem,
                    "a_proposal": r.agents_proposals.get("A", ""),
                    "b_proposal": r.agents_proposals.get("B", ""),
                    "a_score": r.a_score,
                    "b_score": r.b_score,
                    "judge_evaluation": r.judge_evaluation,
                    "timestamp": r.timestamp.isoformat()
                } for r in self.session.rounds
            ]
        }
