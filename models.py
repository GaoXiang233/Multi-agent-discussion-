import os
import json
from datetime import datetime
from typing import Dict, List, Optional


class AgentConfig:
    """智能体配置信息"""
    def __init__(self, name: str, api_key: str, model: str):
        self.name = name
        self.api_key = api_key
        self.model = model


class DiscussionRound:
    """讨论轮次数据结构"""
    def __init__(self, round_num: int, problem: str):
        self.round_num = round_num
        self.problem = problem
        self.agents_proposals: Dict[str, str] = {}  # {agent_name: proposal}
        self.judge_evaluation: Optional[str] = None
        self.a_score: Optional[float] = None
        self.b_score: Optional[float] = None
        self.timestamp = datetime.now()


class DiscussionSession:
    """讨论会话管理"""
    def __init__(self, problem: str, agents: List[AgentConfig], max_rounds: int = 5):
        self.problem = problem
        self.agents = {agent.name: agent for agent in agents}
        self.rounds: List[DiscussionRound] = []
        self.max_rounds = self._validate_max_rounds(max_rounds)
        self.best_solution: Optional[str] = None
        self.best_score: Optional[float] = None
        self.best_round: Optional[int] = None
        self.best_agent: Optional[str] = None
    
    def _validate_max_rounds(self, max_rounds: int) -> int:
        """验证最大讨论轮数的有效性"""
        if max_rounds < 1:
            return 1
        elif max_rounds > 100:
            return 100
        return max_rounds

    def add_round(self, discussion_round: DiscussionRound):
        self.rounds.append(discussion_round)

    def save_session(self, session_file: str):
        """保存会话到文件"""
        session_data = {
            "problem": self.problem,
            "max_rounds": self.max_rounds,
            "best_solution": self.best_solution,
            "best_score": self.best_score,
            "best_round": self.best_round,
            "best_agent": self.best_agent,
            "rounds": [
                {
                    "round_num": r.round_num,
                    "problem": r.problem,
                    "agents_proposals": r.agents_proposals,
                    "judge_evaluation": r.judge_evaluation,
                    "a_score": r.a_score,
                    "b_score": r.b_score,
                    "timestamp": r.timestamp.isoformat()
                } for r in self.rounds
            ]
        }
        
        with open(session_file, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)