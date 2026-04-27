from models import DiscussionSession
from api_client import ModelManager
from discussion_logic import DiscussionLogic
from proposal_storage import ProposalStorage
from judge_evaluator import JudgeEvaluator
from output_formatter import OutputFormatter
from environment_checker import run_environment_check
from datetime import datetime
import os
import sys
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)


class DiscussionManager:
    """讨论管理器 - 整合所有组件实现完整的讨论流程"""
    
    def __init__(self, session_file: str = None, max_rounds: int = 5, output_dir: str = "output"):
        if session_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            # 确保输出目录存在
            os.makedirs(output_dir, exist_ok=True)
            session_file = f"{output_dir}/discussion_session_{timestamp}.json"
        
        self.max_rounds = max_rounds
        self.output_dir = output_dir
        self.model_manager = ModelManager()
        self.discussion_logic = DiscussionLogic(self.model_manager)
        self.proposal_storage = ProposalStorage(session_file)
        self.judge_evaluator = JudgeEvaluator(self.model_manager)
        self.session: DiscussionSession = None
    
    def start_discussion(self, problem: str):
        """开始多智能体讨论"""
        print(f"开始讨论问题：{problem}")
        print(f"最大讨论轮数：{self.max_rounds}")
        
        # 初始化讨论会话
        agents = list(self.model_manager.agents.values())
        self.session = DiscussionSession(problem, agents, self.max_rounds)
        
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
        self.session.best_round = best_round
        self.session.best_agent = best_agent
        
        print(f"\n最佳方案详情：")
        print(f"轮次: 第{best_round}轮")
        print(f"智能体: {best_agent}")
        print(f"评分: {best_score}/10")
        return best_solution


def get_user_input_with_validation(
    prompt: str, 
    default_value=None, 
    validation_func=None,
    error_message: str = "输入无效，请重新输入。"
):
    """
    获取用户输入并进行验证
    
    参数:
        prompt: 提示信息
        default_value: 默认值（如果用户直接回车则使用此值）
        validation_func: 验证函数，返回布尔值
        error_message: 验证失败时显示的错误信息
    
    返回:
        验证通过的用户输入
    """
    while True:
        if default_value is not None:
            user_input = input(f"{prompt} (默认: {default_value}): ").strip()
            if not user_input:
                return default_value
        else:
            user_input = input(f"{prompt}: ").strip()
        
        if validation_func is None or validation_func(user_input):
            return user_input
        else:
            print(error_message)


def validate_max_rounds(input_str: str) -> bool:
    """验证最大讨论轮数输入"""
    try:
        value = int(input_str)
        return 1 <= value <= 100
    except ValueError:
        return False


def main():
    """主函数 - 演示如何使用讨论管理器"""
    # 1. 运行环境检查
    logger.info("正在检查环境配置...")
    env_passed, env_results = run_environment_check(auto_fix=True)
    
    # 检查是否有严重错误
    if not env_passed:
        summary = env_results.get("summary", {})
        errors = summary.get("errors", [])
        
        print("\n" + "!" * 70)
        print("环境配置检查失败！".center(70))
        print("!" * 70)
        print("\n请修复以下问题后重试：")
        for error in errors:
            print(f"  - {error}")
        
        # 检查是否自动修复了一些问题
        if env_results.get("auto_fixed"):
            print("\n✓ 已自动修复以下问题：")
            for fixed in env_results["auto_fixed"]:
                print(f"  - {fixed}")
            print("\n请编辑 .env 文件，填入你的真实API密钥后重新运行。")
        
        print("\n" + "!" * 70)
        
        # 询问用户是否继续（如果是警告而非错误）
        user_choice = input("\n是否继续运行？(y/N): ").strip().lower()
        if user_choice != 'y':
            logger.info("用户选择退出，程序终止")
            sys.exit(1)
        logger.warning("用户选择忽略环境检查错误，继续运行")
    
    # 2. 显示系统标题
    print("\n" + OutputFormatter.format_header(
        "多智能体讨论系统 v2.0",
        "Multi-agent Discussion System"
    ))
    print()
    
    # 让用户输入最大讨论轮数
    max_rounds_str = get_user_input_with_validation(
        prompt="请输入最大讨论轮数 (1-100)",
        default_value=5,
        validation_func=validate_max_rounds,
        error_message="请输入 1-100 之间的整数。"
    )
    max_rounds = int(max_rounds_str)
    
    # 让用户输入要讨论的问题
    problem = get_user_input_with_validation(
        prompt="请输入你想讨论的问题",
        default_value=None,
        validation_func=lambda x: len(x.strip()) > 0,
        error_message="问题不能为空，请重新输入。"
    )
    
    # 创建讨论管理器
    manager = DiscussionManager(max_rounds=max_rounds)
    
    # 显示讨论配置
    print()
    print(OutputFormatter.format_discussion_config(problem, max_rounds))
    print()
    
    # 开始讨论
    logger.info("开始讨论流程...")
    best_solution = manager.start_discussion(problem)
    logger.info("讨论流程结束")
    
    # 显示讨论过程摘要
    if manager.session:
        print(OutputFormatter.format_discussion_summary(manager.session))
    
    # 显示最终结论
    print(OutputFormatter.format_final_conclusion(
        manager.session,
        best_solution
    ))
    
    # 显示成功消息
    print(OutputFormatter.format_success_message(
        f"讨论结果已保存到: {manager.proposal_storage.session_file}"
    ))


if __name__ == "__main__":
    main()