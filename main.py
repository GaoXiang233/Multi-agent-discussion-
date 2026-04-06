from models import DiscussionSession
from api_client import ModelManager
from discussion_logic import DiscussionLogic
from proposal_storage import ProposalStorage
from judge_evaluator import JudgeEvaluator
from datetime import datetime
import os


class DiscussionManager:
    """讨论管理器 - 整合所有组件实现完整的讨论流程"""
    
    def __init__(self, session_file: str = None):
        if session_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_file = f"output/discussion_session_{timestamp}.json"
        
        self.model_manager = ModelManager()
        self.discussion_logic = DiscussionLogic(self.model_manager)
        self.proposal_storage = ProposalStorage(session_file)
        self.judge_evaluator = JudgeEvaluator(self.model_manager)
        self.session: DiscussionSession = None
    
    def start_discussion(self, problem: str):
        """开始多智能体讨论"""
        print(f"开始讨论问题：{problem}")
        
        # 初始化讨论会话
        agents = list(self.model_manager.agents.values())
        self.session = DiscussionSession(problem, agents)
        
        # 第一轮：A和B生成初始方案，不调用裁判
        first_round = self.discussion_logic.first_round_discussion(problem)
        self.session.add_round(first_round)
        self.proposal_storage.save_proposal(first_round)
        
        # 从第二轮开始，进行批驳-评判循环
        for round_num in range(2, self.session.max_rounds + 1):
            print(f"--- 第{round_num}轮讨论开始 ---")
            
            # 获取上一轮讨论结果
            previous_round = self.session.rounds[-1]
            
            # A整合B的方案，B整合A的方案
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
        best_round = 0
        best_agent = ""

        # 遍历所有评判过的轮次（从第2轮开始）
        for i in range(1, len(self.session.rounds)):
            round_data = self.session.rounds[i]
            if round_data.judge_evaluation:
                # 重新解析此轮的评判结果来获取评分
                proposal_a = round_data.agents_proposals.get("A", "")
                proposal_b = round_data.agents_proposals.get("B", "")
                _, score, _ = self.judge_evaluator._parse_evaluation(
                    round_data.judge_evaluation, 
                    proposal_a, 
                    proposal_b
                )
                
                if score > best_score:
                    best_score = score
                    # 选择此轮中评分较高的方案
                    import re
                    a_score_match = re.search(r"A方案评分：(\d+\.?\d*)", round_data.judge_evaluation)
                    b_score_match = re.search(r"B方案评分：(\d+\.?\d*)", round_data.judge_evaluation)
                    
                    a_score = float(a_score_match.group(1)) if a_score_match else 0
                    b_score = float(b_score_match.group(1)) if b_score_match else 0
                    
                    if a_score >= b_score:
                        best_solution = proposal_a
                        best_agent = "A"
                    else:
                        best_solution = proposal_b
                        best_agent = "B"
                    best_round = round_data.round_num

        self.session.best_score = best_score
        print(f"\n最佳方案详情：")
        print(f"轮次: 第{best_round}轮")
        print(f"智能体: {best_agent}")
        print(f"评分: {best_score}/10")
        return best_solution


def main():
    """主函数 - 演示如何使用讨论管理器"""
    # 创建讨论管理器
    manager = DiscussionManager()
    
    # 让用户输入要讨论的问题
    problem = input("请输入你想讨论的问题: ")
    
    # 开始讨论
    best_solution = manager.start_discussion(problem)
    
    print("\n" + "="*50)
    print("讨论结束！")
    print(f"最佳解决方案：{best_solution}")
    print("="*50)


if __name__ == "__main__":
    main()