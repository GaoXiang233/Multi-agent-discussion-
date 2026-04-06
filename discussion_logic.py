from models import DiscussionRound
from api_client import ModelManager


class DiscussionLogic:
    """多智能体讨论核心逻辑"""
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
    
    def first_round_discussion(self, problem: str) -> DiscussionRound:
        """第一轮讨论：A和B分别生成结构化的初始方案"""
        print("开始第一轮讨论...")
        
        round_data = DiscussionRound(1, problem)
        
        # A讨论者生成初始方案
        prompt_a = f"""请为以下问题提供一个详细、结构化的解决方案：{problem}

要求方案包含以下结构：
1. 问题分析
2. 核心理念
3. 技术架构
4. 功能模块
5. 实施步骤
6. 预期效果
7. 风险与挑战"""
        proposal_a = self.model_manager.call_model(
            self.model_manager.get_agent("A"), 
            prompt_a
        )
        round_data.agents_proposals["A"] = proposal_a
        print(f"讨论者A的初始方案: {proposal_a[:200]}...")
        
        # B讨论者生成初始方案
        prompt_b = f"""请为以下问题提供一个详细、结构化的解决方案：{problem}

要求方案包含以下结构：
1. 问题分析
2. 核心理念
3. 技术架构
4. 功能模块
5. 实施步骤
6. 预期效果
7. 风险与挑战"""
        proposal_b = self.model_manager.call_model(
            self.model_manager.get_agent("B"), 
            prompt_b
        )
        round_data.agents_proposals["B"] = proposal_b
        print(f"讨论者B的初始方案: {proposal_b[:200]}...")
        
        return round_data
    
    def subsequent_round_discussion(self, previous_round: DiscussionRound) -> DiscussionRound:
        """后续轮次讨论：A整合B的方案形成新方案，B整合A的方案形成新方案"""
        round_num = previous_round.round_num + 1
        print(f"开始第{round_num}轮讨论...")
        
        round_data = DiscussionRound(round_num, previous_round.problem)
        
        # A分析B的方案，吸收其优点，结合自己的观点，形成一个更完整的方案
        proposal_b = previous_round.agents_proposals.get("B", "")
        previous_proposal_a = previous_round.agents_proposals.get("A", "")
        
        prompt_a = f"""问题：{previous_round.problem}

上一轮A的方案：{previous_proposal_a}

上一轮B的方案：{proposal_b}

请仔细分析A和B两个方案的优点和不足，然后提出一个整合了两个方案优点的全新、更完善的解决方案。
要求：
1. 保留B方案中的优点和创新点
2. 修正B方案的不足之处
3. 融合A方案中可行的想法
4. 提出你自己（A）的独特见解和改进
5. 输出一个结构完整、逻辑清晰、具有可操作性的综合方案"""
        
        new_proposal_a = self.model_manager.call_model(
            self.model_manager.get_agent("A"), 
            prompt_a
        )
        round_data.agents_proposals["A"] = new_proposal_a
        print(f"讨论者A整合后的方案: {new_proposal_a[:200]}...")
        
        # B分析A的方案，吸收其优点，结合自己的观点，形成一个更完整的方案
        proposal_a = previous_round.agents_proposals.get("A", "")
        previous_proposal_b = previous_round.agents_proposals.get("B", "")
        
        prompt_b = f"""问题：{previous_round.problem}

上一轮A的方案：{proposal_a}

上一轮B的方案：{previous_proposal_b}

请仔细分析A和B两个方案的优点和不足，然后提出一个整合了两个方案优点的全新、更完善的解决方案。
要求：
1. 保留A方案中的优点和创新点
2. 修正A方案的不足之处
3. 融合B方案中可行的想法
4. 提出你自己（B）的独特见解和改进
5. 输出一个结构完整、逻辑清晰、具有可操作性的综合方案"""
        
        new_proposal_b = self.model_manager.call_model(
            self.model_manager.get_agent("B"), 
            prompt_b
        )
        round_data.agents_proposals["B"] = new_proposal_b
        print(f"讨论者B整合后的方案: {new_proposal_b[:200]}...")
        
        return round_data