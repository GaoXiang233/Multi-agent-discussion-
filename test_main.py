import json
import re
from datetime import datetime
from typing import Dict, List, Optional


class MockAgentConfig:
    """模拟智能体配置信息"""
    def __init__(self, name: str, api_key: str, model: str):
        self.name = name
        self.api_key = api_key
        self.model = model


class MockDiscussionRound:
    """模拟讨论轮次数据结构"""
    def __init__(self, round_num: int, problem: str):
        self.round_num = round_num
        self.problem = problem
        self.agents_proposals: Dict[str, str] = {}  # {agent_name: proposal}
        self.judge_evaluation: Optional[str] = None
        self.timestamp = datetime.now()


class MockDiscussionSession:
    """模拟讨论会话管理"""
    def __init__(self, problem: str, agents: List[MockAgentConfig]):
        self.problem = problem
        self.agents = {agent.name: agent for agent in agents}
        self.rounds: List[MockDiscussionRound] = []
        self.max_rounds = 5
        self.best_solution: Optional[str] = None
        self.best_score: Optional[float] = None

    def add_round(self, discussion_round: MockDiscussionRound):
        self.rounds.append(discussion_round)

    def save_session(self, session_file: str):
        """保存会话到文件"""
        session_data = {
            "problem": self.problem,
            "max_rounds": self.max_rounds,
            "best_solution": self.best_solution,
            "best_score": self.best_score,
            "rounds": [
                {
                    "round_num": r.round_num,
                    "problem": r.problem,
                    "agents_proposals": r.agents_proposals,
                    "judge_evaluation": r.judge_evaluation,
                    "timestamp": r.timestamp.isoformat()
                } for r in self.rounds
            ]
        }
        
        with open(session_file, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)


class MockDiscussionLogic:
    """模拟多智能体讨论核心逻辑"""
    
    def __init__(self):
        pass
    
    def first_round_discussion(self, problem: str) -> MockDiscussionRound:
        """第一轮讨论：A和B分别生成初始方案"""
        print("开始第一轮讨论...")
        
        round_data = MockDiscussionRound(1, problem)
        
        # 模拟A讨论者生成初始方案
        proposal_a = f"""模拟A的方案：为解决'{problem}'，我建议开发一个AI心理助手，具备情感识别、对话治疗和情绪跟踪功能。"""      
        round_data.agents_proposals["A"] = proposal_a
        print(f"讨论者A的方案: {proposal_a}")
        
        # 模拟B讨论者生成初始方案
        proposal_b = f"模拟B的方案：为解决'{problem}'，我建议创建一个AI陪伴系统，结合认知行为疗法和日常活动引导。"     
        round_data.agents_proposals["B"] = proposal_b
        print(f"讨论者B的方案: {proposal_b}")
        
        return round_data
    
    def subsequent_round_discussion(self, previous_round: MockDiscussionRound) -> MockDiscussionRound:
        """后续轮次讨论：A批驳B的方案，B批驳A的方案"""
        round_num = previous_round.round_num + 1
        print(f"开始第{round_num}轮讨论...")
        
        round_data = MockDiscussionRound(round_num, previous_round.problem)
        
        # A接受B的方案并进行批驳和修改
        proposal_b = previous_round.agents_proposals.get("B", "")
        new_proposal_a = f"模拟A对B方案的批驳和改进：B的方案缺少情感深度识别。我的改进方案是增强情感识别模块，加入生物反馈机制。"     
        round_data.agents_proposals["A"] = new_proposal_a
        print(f"讨论者A对B方案的批驳和改进: {new_proposal_a}")
        
        # B接受A的方案并进行批驳和修改
        proposal_a = previous_round.agents_proposals.get("A", "")
        new_proposal_b = f"模拟B对A方案的批驳和改进：A的方案过于技术化。我的改进方案是强化日常活动引导，让AI更贴近用户生活。"""        
        round_data.agents_proposals["B"] = new_proposal_b
        print(f"讨论者B对A方案的批驳和改进: {new_proposal_b}")
        
        return round_data


class MockProposalStorage:
    """模拟方案存储和版本追踪"""
    
    def __init__(self, session_file: str = "discussion_session.json"):
        self.session_file = session_file
        self.proposals_history: List[Dict] = []
    
    def save_proposal(self, round_data: MockDiscussionRound):
        """保存讨论轮次的方案"""
        round_info = {
            "round_num": round_data.round_num,
            "problem": round_data.problem,
            "agents_proposals": round_data.agents_proposals.copy(),
            "judge_evaluation": round_data.judge_evaluation,
            "timestamp": round_data.timestamp.isoformat()
        }
        
        self.proposals_history.append(round_info)
        self._persist_to_file()
    
    def _persist_to_file(self):
        """将方案历史持久化到文件"""
        with open(self.session_file, 'w', encoding='utf-8') as f:
            json.dump(self.proposals_history, f, ensure_ascii=False, indent=2)


class MockJudgeEvaluator:
    """模拟裁判评判机制"""
    
    def __init__(self):
        pass
    
    def evaluate_proposals(self, current_round: MockDiscussionRound) -> tuple[Optional[str], float, str]:
        """
        模拟裁判对A和B的方案进行评判
        返回: (最佳方案, 评分, 评判理由)
        """
        problem = current_round.problem
        proposal_a = current_round.agents_proposals.get("A", "")
        proposal_b = current_round.agents_proposals.get("B", "")
        
        # 模拟评判结果
        judge_response = f"""
分析：两个方案都具有创新性，A方案技术导向更强，B方案更注重用户体验。
A方案评分：7.5
B方案评分：8.0
更优方案：B
评判理由：B方案更注重实用性，更容易被用户接受。
完美解决：否
"""
        
        # 解析评判结果
        best_solution = proposal_b  # 根据模拟结果，B方案更优
        score = 8.0
        reason = "B方案更注重实用性，更容易被用户接受。"        
        # 更新当前轮次的评判结果
        current_round.judge_evaluation = judge_response
        
        return best_solution, score, reason
    
    def is_perfect_solution(self, judge_response: str) -> bool:
        """判断是否为完美解决方案"""
        return "完美解决：是" in judge_response


class MockDiscussionManager:
    """模拟讨论管理器 - 整合所有组件实现完整的讨论流程"""
    
    def __init__(self, session_file: str = "discussion_session.json"):
        self.discussion_logic = MockDiscussionLogic()
        self.proposal_storage = MockProposalStorage(session_file)
        self.judge_evaluator = MockJudgeEvaluator()
        self.session: MockDiscussionSession = None
    
    def start_discussion(self, problem: str):
        """开始多智能体讨论"""
        print(f"开始讨论问题：{problem}")
        
        # 初始化讨论会话
        agents = [MockAgentConfig("A", "", "mock"), MockAgentConfig("B", "", "mock"), MockAgentConfig("C", "", "mock")]
        self.session = MockDiscussionSession(problem, agents)
        
        # 第一轮：A和B生成初始方案，不调用裁判
        first_round = self.discussion_logic.first_round_discussion(problem)
        self.session.add_round(first_round)
        self.proposal_storage.save_proposal(first_round)
        
        # 从第二轮开始，进行批驳-评判循环
        for round_num in range(2, self.session.max_rounds + 1):
            print(f"n--- 第{round_num}轮讨论开始 ---")
            
            # 获取上一轮讨论结果
            previous_round = self.session.rounds[-1]
            
            # A批驳B的方案，B批驳A的方案
            current_round = self.discussion_logic.subsequent_round_discussion(previous_round)
            
            # 调用裁判对新方案进行评判
            best_solution, score, reason = self.judge_evaluator.evaluate_proposals(current_round)
            
            print(f"裁判评判结果：")
            print(f"最佳方案评分：{score}/10")
            print(f"评判理由：{reason}")
            
            # 检查是否为完美解决方案
            if self.judge_evaluator.is_perfect_solution(current_round.judge_evaluation):
                print("找到了完美解决方案！")
                self.session.best_solution = best_solution
                self.session.best_score = score
                self.session.add_round(current_round)
                self.proposal_storage.save_proposal(current_round)
                self.session.save_session(self.proposal_storage.session_file)
                return best_solution
            
            # 如果不是完美解决方案，继续下一轮
            self.session.add_round(current_round)
            self.proposal_storage.save_proposal(current_round)
        
        # 如果达到最大轮数仍未找到完美解决方案，则选择评分最高的方案
        print(f"已达到最大讨论轮数({self.session.max_rounds})，选择最优方案")
        best_overall_solution = self._select_best_overall_solution()
        self.session.best_solution = best_overall_solution
        self.session.save_session(self.proposal_storage.session_file)
        
        return best_overall_solution
    
    def _select_best_overall_solution(self) -> str:
        """从所有轮次中选择最佳方案"""
        best_score = 0
        best_solution = ""
        
        # 遍历所有评判过的轮次（从第2轮开始）
        for i in range(1, len(self.session.rounds)):
            round_data = self.session.rounds[i]
            if round_data.judge_evaluation:
                # 重新解析此轮的评判结果来获取评分
                proposal_a = round_data.agents_proposals.get("A", "")
                proposal_b = round_data.agents_proposals.get("B", "")
                _, score, _ = self._parse_evaluation(
                    round_data.judge_evaluation, 
                    proposal_a, 
                    proposal_b
                )
                
                if score > best_score:
                    best_score = score
                    # 选择此轮中评分较高的方案
                    a_score_match = None
                    b_score_match = None
                    import re
                    a_score_match = re.search(r"A方案评分：(\\d+.?\\d*)", round_data.judge_evaluation)
                    b_score_match = re.search(r"B方案评分：(\\d+\\.?\\d*)", round_data.judge_evaluation)
                    
                    a_score = float(a_score_match.group(1)) if a_score_match else 0
                    b_score = float(b_score_match.group(1)) if b_score_match else 0
                    
                    if a_score >= b_score:
                        best_solution = proposal_a
                    else:
                        best_solution = proposal_b
        
        self.session.best_score = best_score
        return best_solution
    
    def _parse_evaluation(self, judge_response: str, proposal_a: str, proposal_b: str) -> tuple:
        """解析评判结果的辅助方法"""
        import re
        # 默认值
        score = 0.0
        reason = judge_response
        
        # 尝试查找更优方案
        best_solution = proposal_b  # 默认B
        
        # 尝试提取评分
        a_score_match = re.search(r"A方案评分：(\\d+\\.?\\d*)", judge_response)
        b_score_match = re.search(r"B方案评分：(\\d+\\.?\\d*)", judge_response)
        
        a_score = float(a_score_match.group(1)) if a_score_match else 0
        b_score = float(b_score_match.group(1)) if b_score_match else 0
        
        # 使用较高评分作为最终评分
        score = max(a_score, b_score)
        
        # 提取评判理由
        reason_match = re.search(r"评判理由：(.+?)(?:完美解决|$)", judge_response, re.DOTALL)
        if reason_match:
            reason = reason_match.group(1).strip()
        
        return best_solution, score, reason


def main():
    """主函数 - 演示如何使用讨论管理器"""
    # 创建讨论管理器
    manager = MockDiscussionManager()
    
    # 设置要讨论的问题
    problem = "我想设计一个能够治疗抑郁症的AI小伙伴"
    
    # 开始讨论
    best_solution = manager.start_discussion(problem)
    
    print("\n" + "="*50)
    print("讨论结束！")
    print(f"最佳解决方案：{best_solution}")
    print("="*50)


if __name__ == "__main__":
    main()