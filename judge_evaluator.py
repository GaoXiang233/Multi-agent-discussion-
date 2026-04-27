from models import DiscussionRound
from api_client import ModelManager
from typing import Tuple, Optional, Dict, List
import re
import logging


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EvaluationDimensions:
    """评价维度定义"""
    
    # 核心评价维度及其权重
    DIMENSIONS = {
        "可行性": {
            "weight": 0.25,
            "description": "方案是否具有实际可操作性，技术上是否可行",
            "keywords": ["可行", "可操作", "技术", "实现", "落地", "执行", "部署"]
        },
        "完整性": {
            "weight": 0.20,
            "description": "方案是否全面覆盖问题的各个方面",
            "keywords": ["完整", "全面", "覆盖", "各方面", "所有", "细节", "周全"]
        },
        "创新性": {
            "weight": 0.15,
            "description": "方案是否有创新思维，是否提供了新的视角",
            "keywords": ["创新", "新颖", "独特", "新视角", "突破", "创意", "原创"]
        },
        "可扩展性": {
            "weight": 0.15,
            "description": "方案是否易于扩展和维护，是否考虑了未来需求",
            "keywords": ["扩展", "维护", "未来", "升级", "迭代", "适应", "灵活"]
        },
        "风险评估": {
            "weight": 0.15,
            "description": "方案是否考虑了潜在风险和应对措施",
            "keywords": ["风险", "挑战", "应对", "预案", "防范", "安全", "稳定性"]
        },
        "效率": {
            "weight": 0.10,
            "description": "方案是否高效，资源利用是否合理",
            "keywords": ["高效", "优化", "性能", "资源", "速度", "成本", "节省"]
        }
    }
    
    @classmethod
    def get_total_weight(cls) -> float:
        """获取总权重"""
        return sum(dim["weight"] for dim in cls.DIMENSIONS.values())


class ScoreNormalizer:
    """评分归一化工具"""
    
    @staticmethod
    def normalize_score(score: float, min_val: float = 0, max_val: float = 10) -> float:
        """
        将评分归一化到指定范围
        
        参数:
            score: 原始评分
            min_val: 最小值
            max_val: 最大值
        
        返回:
            归一化后的评分
        """
        if score < min_val:
            return min_val
        elif score > max_val:
            return max_val
        return score
    
    @staticmethod
    def calculate_weighted_score(
        dimension_scores: Dict[str, float],
        weights: Dict[str, float]
    ) -> float:
        """
        计算加权评分
        
        参数:
            dimension_scores: 各维度的评分
            weights: 各维度的权重
        
        返回:
            加权后的总评分
        """
        total_score = 0.0
        total_weight = 0.0
        
        for dim, score in dimension_scores.items():
            if dim in weights:
                weight = weights[dim]
                total_score += score * weight
                total_weight += weight
        
        if total_weight == 0:
            return 0.0
        
        # 归一化到0-10分
        return (total_score / total_weight) * 10


class JudgeEvaluator:
    """裁判评判机制"""
    
    # 完美解决方案的阈值
    PERFECT_SCORE_THRESHOLD = 9.0
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self.evaluation_history: List[Dict] = []
    
    def _build_enhanced_evaluation_prompt(
        self, 
        problem: str, 
        proposal_a: str, 
        proposal_b: str
    ) -> str:
        """
        构建增强版的评判提示
        
        包含多维度评价要求，让评判更客观、更详细
        """
        # 构建维度说明
        dimension_descriptions = "\n".join([
            f"  {i+1}. {dim_name}（权重{dim_info['weight']*100:.0f}%）：{dim_info['description']}"
            for i, (dim_name, dim_info) in enumerate(EvaluationDimensions.DIMENSIONS.items())
        ])
        
        prompt = f"""
你是一位经验丰富、客观公正的裁判专家。请对以下两个方案进行全面、细致的评判。

## 原始问题
{problem}

## 方案A（来自讨论者A）
{proposal_a}

## 方案B（来自讨论者B）
{proposal_b}

## 评判要求

请从以下多个维度对两个方案进行综合评价：

{dimension_descriptions}

## 输出格式要求

请严格按照以下格式输出你的评判结果：

```
【总体分析】
[对两个方案的整体比较分析，包括各自的优缺点]

【多维度评分】
A方案评分：
  可行性: [0-10分]
  完整性: [0-10分]
  创新性: [0-10分]
  可扩展性: [0-10分]
  风险评估: [0-10分]
  效率: [0-10分]

B方案评分：
  可行性: [0-10分]
  完整性: [0-10分]
  创新性: [0-10分]
  可扩展性: [0-10分]
  风险评估: [0-10分]
  效率: [0-10分]

【综合评分】
A方案综合得分: [加权后的总分，0-10分]
B方案综合得分: [加权后的总分，0-10分]

【更优方案】
[A/B/都不行]

【评判理由】
[详细说明为什么选择该方案，以及两个方案的具体对比]

【完美解决】
[是/否]

【改进建议】
[对胜出方案的改进建议，或对两个方案的综合改进建议]
```

## 评分标准说明

- 0-3分：方案存在严重缺陷，基本不可行
- 4-6分：方案有一定可行性，但存在明显不足
- 7-8分：方案较好，但仍有改进空间
- 9-10分：方案非常完善，接近完美

请确保你的评判客观、公正、详细，基于方案的实际内容而非主观偏好。
"""
        
        return prompt
    
    def _extract_dimension_scores(self, response: str, agent_label: str) -> Dict[str, float]:
        """
        从裁判响应中提取多维度评分
        
        参数:
            response: 裁判的响应文本
            agent_label: 智能体标签（"A"或"B"）
        
        返回:
            各维度的评分字典
        """
        scores = {}
        
        # 尝试多种模式匹配评分
        patterns = [
            # 模式1："可行性: X分" 或 "可行性：X分"
            r"{agent_label}方案评分[：:].*?{dim}[：:]\s*(\d+(?:\.\d+)?)",
            # 模式2："{dim}: X分" 在 {agent_label}方案评分区域
            r"{dim}[：:]\s*(\d+(?:\.\d+)?)",
        ]
        
        for dim_name in EvaluationDimensions.DIMENSIONS.keys():
            score = None
            
            # 尝试多种匹配模式
            for pattern_template in patterns:
                pattern = pattern_template.format(
                    agent_label=agent_label,
                    dim=dim_name
                )
                match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
                if match:
                    try:
                        score = float(match.group(1))
                        score = ScoreNormalizer.normalize_score(score, 0, 10)
                        break
                    except (ValueError, IndexError):
                        continue
            
            # 如果没有找到明确的评分，尝试基于关键词进行估算
            if score is None:
                score = self._estimate_score_from_keywords(response, dim_name, agent_label)
            
            scores[dim_name] = score
        
        return scores
    
    def _estimate_score_from_keywords(
        self, 
        response: str, 
        dimension: str, 
        agent_label: str
    ) -> float:
        """
        基于关键词估算评分（备用方法）
        
        当无法从格式化输出中提取评分时使用
        """
        # 获取该维度的关键词
        dim_info = EvaluationDimensions.DIMENSIONS.get(dimension, {})
        keywords = dim_info.get("keywords", [])
        
        # 简单的情感分析
        positive_indicators = ["好", "优秀", "完善", "可行", "全面", "创新", "强"]
        negative_indicators = ["差", "弱", "不足", "缺陷", "问题", "风险高", "不可行"]
        
        # 统计关键词出现次数
        pos_count = 0
        neg_count = 0
        
        # 查找agent_label相关的段落
        agent_pattern = rf"{agent_label}方案(?:评分)?[：:].*?(?=(?:[AB]方案|综合评分|更优方案|$))"
        agent_match = re.search(agent_pattern, response, re.DOTALL | re.IGNORECASE)
        
        if agent_match:
            agent_text = agent_match.group(0)
            
            # 统计正面和负面词汇
            for keyword in keywords:
                if keyword in agent_text:
                    pos_count += 1
            
            for indicator in positive_indicators:
                if indicator in agent_text:
                    pos_count += 2
            
            for indicator in negative_indicators:
                if indicator in agent_text:
                    neg_count += 2
        
        # 基于统计计算分数
        if pos_count == 0 and neg_count == 0:
            # 没有找到任何信息，返回默认中间分
            return 5.0
        
        total = pos_count + neg_count
        if total == 0:
            return 5.0
        
        # 归一化到0-10分
        score = (pos_count / total) * 10
        return ScoreNormalizer.normalize_score(score, 0, 10)
    
    def _calculate_weighted_score(self, dimension_scores: Dict[str, float]) -> float:
        """
        计算加权评分
        
        参数:
            dimension_scores: 各维度的评分
        
        返回:
            加权后的总评分
        """
        # 构建权重字典
        weights = {
            dim: info["weight"] 
            for dim, info in EvaluationDimensions.DIMENSIONS.items()
        }
        
        return ScoreNormalizer.calculate_weighted_score(dimension_scores, weights)
    
    def _parse_evaluation_enhanced(
        self, 
        judge_response: str, 
        proposal_a: str, 
        proposal_b: str
    ) -> Tuple[Optional[str], float, str, float, float, Dict, Dict]:
        """
        增强版的评判结果解析
        
        返回:
            (最佳方案, 综合评分, 评判理由, A方案评分, B方案评分, A维度评分, B维度评分)
        """
        # 提取多维度评分
        a_dimension_scores = self._extract_dimension_scores(judge_response, "A")
        b_dimension_scores = self._extract_dimension_scores(judge_response, "B")
        
        # 计算加权评分
        a_weighted_score = self._calculate_weighted_score(a_dimension_scores)
        b_weighted_score = self._calculate_weighted_score(b_dimension_scores)
        
        # 尝试从响应中提取显式的综合评分
        a_explicit_match = re.search(
            r"A方案综合得分[：:]\s*(\d+(?:\.\d+)?)", 
            judge_response, 
            re.IGNORECASE
        )
        b_explicit_match = re.search(
            r"B方案综合得分[：:]\s*(\d+(?:\.\d+)?)", 
            judge_response, 
            re.IGNORECASE
        )
        
        # 如果有显式评分，使用显式评分；否则使用计算出的加权评分
        a_final_score = float(a_explicit_match.group(1)) if a_explicit_match else a_weighted_score
        b_final_score = float(b_explicit_match.group(1)) if b_explicit_match else b_weighted_score
        
        # 归一化评分
        a_final_score = ScoreNormalizer.normalize_score(a_final_score, 0, 10)
        b_final_score = ScoreNormalizer.normalize_score(b_final_score, 0, 10)
        
        # 确定最佳方案
        best_solution = None
        final_score = max(a_final_score, b_final_score)
        
        # 尝试查找显式的更优方案
        explicit_winner = None
        
        # 多种匹配模式
        winner_patterns = [
            r"更优方案[：:]\s*([AB])",
            r"最佳方案[：:]\s*([AB])",
            r"胜出方案[：:]\s*([AB])",
        ]
        
        for pattern in winner_patterns:
            match = re.search(pattern, judge_response, re.IGNORECASE)
            if match:
                explicit_winner = match.group(1).upper()
                break
        
        if explicit_winner == "A":
            best_solution = proposal_a
            final_score = a_final_score
        elif explicit_winner == "B":
            best_solution = proposal_b
            final_score = b_final_score
        else:
            # 如果没有显式声明，根据评分决定
            if a_final_score > b_final_score:
                best_solution = proposal_a
            elif b_final_score > a_final_score:
                best_solution = proposal_b
            else:
                # 评分相同，选择更详细的方案
                if len(proposal_a) >= len(proposal_b):
                    best_solution = proposal_a
                else:
                    best_solution = proposal_b
        
        # 提取评判理由
        reason = self._extract_reason(judge_response)
        
        # 记录评分历史
        self.evaluation_history.append({
            "a_scores": a_dimension_scores,
            "b_scores": b_dimension_scores,
            "a_final": a_final_score,
            "b_final": b_final_score,
            "best_solution": "A" if best_solution == proposal_a else "B" if best_solution == proposal_b else "None"
        })
        
        logger.info(f"裁判评分完成 - A: {a_final_score:.1f}, B: {b_final_score:.1f}, 更优: {'A' if best_solution == proposal_a else 'B'}")
        
        return best_solution, final_score, reason, a_final_score, b_final_score, a_dimension_scores, b_dimension_scores
    
    def _extract_reason(self, judge_response: str) -> str:
        """
        从裁判响应中提取评判理由
        """
        # 多种匹配模式
        reason_patterns = [
            r"评判理由[：:]\s*(.+?)(?=(?:完美解决|改进建议|$))",
            r"理由[：:]\s*(.+?)(?=(?:完美解决|改进建议|$))",
            r"总体分析[：:]\s*(.+?)(?=(?:多维度评分|$))",
        ]
        
        for pattern in reason_patterns:
            match = re.search(pattern, judge_response, re.DOTALL | re.IGNORECASE)
            if match:
                reason = match.group(1).strip()
                if len(reason) > 0:
                    return reason
        
        # 如果没有找到专门的理由部分，返回整个响应的前500字符
        return judge_response[:500] + "..." if len(judge_response) > 500 else judge_response
    
    def is_perfect_solution(self, judge_response: str, score: float = None) -> bool:
        """
        判断是否为完美解决方案
        
        参数:
            judge_response: 裁判响应
            score: 可选的评分值
        
        返回:
            是否为完美解决方案
        """
        # 检查文本中的显式声明
        perfect_patterns = [
            r"完美解决[：:]\s*是",
            r"是否完美[：:]\s*是",
        ]
        
        for pattern in perfect_patterns:
            if re.search(pattern, judge_response, re.IGNORECASE):
                return True
        
        # 如果提供了评分，检查是否达到阈值
        if score is not None and score >= self.PERFECT_SCORE_THRESHOLD:
            return True
        
        return False
    
    def evaluate_proposals(self, current_round: DiscussionRound) -> Tuple[Optional[str], float, str]:
        """
        裁判对A和B的方案进行评判（增强版）
        
        返回: (最佳方案, 评分, 评判理由)
        """
        problem = current_round.problem
        proposal_a = current_round.agents_proposals.get("A", "")
        proposal_b = current_round.agents_proposals.get("B", "")
        
        logger.info(f"开始裁判评价 - 轮次: {current_round.round_num}")
        
        # 构建增强版的评判提示
        evaluation_prompt = self._build_enhanced_evaluation_prompt(
            problem, proposal_a, proposal_b
        )
        
        # 调用裁判模型进行评判
        judge_response = self.model_manager.call_model(
            self.model_manager.get_agent("C"),  # C为裁判
            evaluation_prompt
        )
        
        # 检查是否为错误响应
        if judge_response.startswith("错误:"):
            logger.error(f"裁判模型调用失败: {judge_response}")
            # 使用简单的备用策略
            return self._fallback_evaluation(current_round, proposal_a, proposal_b)
        
        # 解析增强版的评判结果
        best_solution, score, reason, a_score, b_score, a_dim_scores, b_dim_scores = self._parse_evaluation_enhanced(
            judge_response, proposal_a, proposal_b
        )
        
        # 更新当前轮次的评判结果和评分
        current_round.judge_evaluation = judge_response
        current_round.a_score = a_score
        current_round.b_score = b_score
        
        # 记录到存储
        self._add_dimension_scores_to_round(current_round, a_dim_scores, b_dim_scores)
        
        logger.info(f"裁判评价完成 - 最佳方案评分: {score:.1f}/10")
        
        return best_solution, score, reason
    
    def _fallback_evaluation(
        self, 
        current_round: DiscussionRound, 
        proposal_a: str, 
        proposal_b: str
    ) -> Tuple[Optional[str], float, str]:
        """
        备用评价策略（当AI模型调用失败时使用）
        
        基于简单的启发式规则进行评价
        """
        logger.warning("使用备用评价策略")
        
        # 简单的启发式规则
        # 1. 比较方案长度（通常更详细的方案更好）
        len_a = len(proposal_a)
        len_b = len(proposal_b)
        
        # 2. 检查是否包含关键词
        keywords = ["步骤", "方案", "方法", "技术", "架构", "模块", "风险", "测试", "部署"]
        
        count_a = sum(1 for kw in keywords if kw in proposal_a)
        count_b = sum(1 for kw in keywords if kw in proposal_b)
        
        # 计算综合分数
        score_a = min(10, (len_a / 100) + count_a)
        score_b = min(10, (len_b / 100) + count_b)
        
        # 归一化
        max_possible = max(score_a, score_b, 1)
        score_a = (score_a / max_possible) * 7  # 备用策略最多给7分
        score_b = (score_b / max_possible) * 7
        
        current_round.a_score = score_a
        current_round.b_score = score_b
        
        # 确定最佳方案
        if score_a >= score_b:
            best_solution = proposal_a
            best_score = score_a
            reason = f"基于方案详细度分析（备用策略）。方案A包含{count_a}个关键词，长度{len_a}字符；方案B包含{count_b}个关键词，长度{len_b}字符。"
        else:
            best_solution = proposal_b
            best_score = score_b
            reason = f"基于方案详细度分析（备用策略）。方案B包含{count_b}个关键词，长度{len_b}字符；方案A包含{count_a}个关键词，长度{len_a}字符。"
        
        current_round.judge_evaluation = reason
        
        return best_solution, best_score, reason
    
    def _add_dimension_scores_to_round(
        self, 
        current_round: DiscussionRound,
        a_dim_scores: Dict[str, float],
        b_dim_scores: Dict[str, float]
    ):
        """
        将多维度评分添加到轮次数据中
        """
        # 这里可以扩展 DiscussionRound 类来存储维度评分
        # 目前我们只记录基本评分
        pass
    
    def get_evaluation_statistics(self) -> Dict:
        """
        获取评价统计信息
        
        返回:
            包含评价历史统计的字典
        """
        if not self.evaluation_history:
            return {"message": "没有评价历史"}
        
        # 计算统计信息
        a_scores = [h["a_final"] for h in self.evaluation_history]
        b_scores = [h["b_final"] for h in self.evaluation_history]
        
        stats = {
            "total_evaluations": len(self.evaluation_history),
            "a_scores": {
                "min": min(a_scores),
                "max": max(a_scores),
                "avg": sum(a_scores) / len(a_scores)
            },
            "b_scores": {
                "min": min(b_scores),
                "max": max(b_scores),
                "avg": sum(b_scores) / len(b_scores)
            },
            "a_wins": sum(1 for h in self.evaluation_history if h["best_solution"] == "A"),
            "b_wins": sum(1 for h in self.evaluation_history if h["best_solution"] == "B"),
        }
        
        return stats