from models import DiscussionRound
from api_client import ModelManager
from typing import Tuple, Optional


class JudgeEvaluator:
    """裁判评判机制"""
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
    
    def evaluate_proposals(self, current_round: DiscussionRound) -> Tuple[Optional[str], float, str]:
        """
        裁判对A和B的方案进行评判
        返回: (最佳方案, 评分, 评判理由)
        """
        problem = current_round.problem
        proposal_a = current_round.agents_proposals.get("A", "")
        proposal_b = current_round.agents_proposals.get("B", "")
        
        # 构建评判提示
        evaluation_prompt = f"""
问题：{problem}

讨论者A的方案：{proposal_a}

讨论者B的方案：{proposal_b}

请作为裁判，对以上两个方案进行评判：
1. 分析两个方案的优缺点
2. 评分（0-10分，10分为完美解决）
3. 判断哪个方案更优（或都不可行）
4. 给出评判理由
5. 判断该方案是否能完美解决原问题（是/否）

请按以下格式输出：
分析：[方案分析]
A方案评分：[0-10分]
B方案评分：[0-10分]
更优方案：[A/B/都不行]
评判理由：[具体理由]
完美解决：[是/否]
"""
        
        # 调用裁判模型进行评判
        judge_response = self.model_manager.call_model(
            self.model_manager.get_agent("C"),  # C为裁判
            evaluation_prompt
        )
        
        # 解析评判结果，包括详细评分
        best_solution, score, reason, a_score, b_score = self.parse_evaluation_with_detailed_scores(
            judge_response, proposal_a, proposal_b
        )
        
        # 更新当前轮次的评判结果和评分
        current_round.judge_evaluation = judge_response
        current_round.a_score = a_score
        current_round.b_score = b_score
        
        return best_solution, score, reason
    
    def _parse_evaluation(self, judge_response: str, proposal_a: str, proposal_b: str) -> Tuple[Optional[str], float, str]:
        """解析裁判的评判结果"""
        # 这里实现解析逻辑，提取关键信息
        import re
        
        # 默认值
        best_solution = None
        score = 0.0
        reason = judge_response
        
        # 尝试查找更优方案
        if "更优方案：A" in judge_response:
            best_solution = proposal_a
        elif "更优方案：B" in judge_response:
            best_solution = proposal_b
        elif "更优方案：都不行" in judge_response:
            best_solution = None
        
        # 尝试提取评分
        a_score_match = re.search(r"A方案评分：(\d+\.?\d*)", judge_response)
        b_score_match = re.search(r"B方案评分：(\d+\.?\d*)", judge_response)
        
        a_score = float(a_score_match.group(1)) if a_score_match else 0
        b_score = float(b_score_match.group(1)) if b_score_match else 0
        
        # 使用较高评分作为最终评分
        score = max(a_score, b_score)
        
        # 提取评判理由
        reason_match = re.search(r"评判理由：(.+?)(?:完美解决|$)", judge_response, re.DOTALL)
        if reason_match:
            reason = reason_match.group(1).strip()
        
        return best_solution, score, reason
    
    def parse_evaluation_with_detailed_scores(self, judge_response: str, proposal_a: str, proposal_b: str) -> Tuple[Optional[str], float, str, float, float]:
        """解析裁判的评判结果，返回详细评分"""
        import re
        
        # 解析基本结果
        best_solution, score, reason = self._parse_evaluation(judge_response, proposal_a, proposal_b)
        
        # 提取A、B方案的详细评分 - 增强正则表达式以匹配更多格式
        a_score_match = re.search(r"A方案评分[：:]\s*(\d+(?:\.\d+)?)", judge_response)
        b_score_match = re.search(r"B方案评分[：:]\s*(\d+(?:\.\d+)?)", judge_response)
        
        a_score = float(a_score_match.group(1)) if a_score_match else 0
        b_score = float(b_score_match.group(1)) if b_score_match else 0
        
        return best_solution, score, reason, a_score, b_score
    
    def is_perfect_solution(self, judge_response: str) -> bool:
        """判断是否为完美解决方案"""
        return "完美解决：是" in judge_response