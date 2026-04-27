"""
输出格式化模块
提供结构化的讨论过程、评分详情、最终结论的展示功能
"""

from typing import Dict, List, Optional
from models import DiscussionSession, DiscussionRound


class OutputFormatter:
    """输出格式化器"""
    
    # 分隔符常量
    SEPARATOR_LINE = "=" * 70
    SECTION_SEPARATOR = "-" * 70
    SUB_SECTION_SEPARATOR = "·" * 50
    
    @staticmethod
    def format_header(title: str, subtitle: str = "") -> str:
        """
        格式化标题头
        
        参数:
            title: 主标题
            subtitle: 副标题（可选）
        
        返回:
            格式化后的标题字符串
        """
        lines = [
            OutputFormatter.SEPARATOR_LINE,
            title.center(70),
        ]
        
        if subtitle:
            lines.append(subtitle.center(70))
        
        lines.append(OutputFormatter.SEPARATOR_LINE)
        
        return "\n".join(lines)
    
    @staticmethod
    def format_section(title: str, content: str) -> str:
        """
        格式化一个节
        
        参数:
            title: 节标题
            content: 节内容
        
        返回:
            格式化后的节字符串
        """
        lines = [
            "",
            f"【{title}】",
            OutputFormatter.SECTION_SEPARATOR,
            content,
        ]
        
        return "\n".join(lines)
    
    @staticmethod
    def format_discussion_config(problem: str, max_rounds: int) -> str:
        """
        格式化讨论配置
        
        参数:
            problem: 讨论问题
            max_rounds: 最大讨论轮数
        
        返回:
            格式化后的配置字符串
        """
        lines = [
            "讨论配置：",
            OutputFormatter.SUB_SECTION_SEPARATOR,
            f"  • 问题描述：{problem}",
            f"  • 最大轮数：{max_rounds} 轮",
            f"  • 参与智能体：A (qwen-max), B (deepseek-chat), C (qwen-turbo) - 裁判",
        ]
        
        return "\n".join(lines)
    
    @staticmethod
    def format_round_header(round_num: int, total_rounds: int) -> str:
        """
        格式化轮次标题
        
        参数:
            round_num: 当前轮次
            total_rounds: 总轮数
        
        返回:
            格式化后的轮次标题字符串
        """
        return OutputFormatter.format_header(
            f"第 {round_num} 轮讨论",
            f"(共 {total_rounds} 轮)"
        )
    
    @staticmethod
    def format_proposal(agent_name: str, proposal: str, max_length: int = 500) -> str:
        """
        格式化智能体方案
        
        参数:
            agent_name: 智能体名称（A/B/C）
            proposal: 方案内容
            max_length: 最大显示长度（用于摘要显示）
        
        返回:
            格式化后的方案字符串
        """
        # 确定智能体的完整名称
        agent_full_names = {
            "A": "A (qwen-max - 讨论者)",
            "B": "B (deepseek-chat - 讨论者)",
            "C": "C (qwen-turbo - 裁判)"
        }
        
        agent_display = agent_full_names.get(agent_name, agent_name)
        
        # 准备显示内容
        if len(proposal) > max_length:
            display_content = proposal[:max_length] + "..."
            truncated = True
        else:
            display_content = proposal
            truncated = False
        
        # 格式化输出
        lines = [
            f"\n>>> 智能体 {agent_display} 的方案：",
            OutputFormatter.SUB_SECTION_SEPARATOR,
            display_content,
        ]
        
        if truncated:
            lines.append(f"\n[注：方案已截断，完整方案已保存到文件中]")
        
        return "\n".join(lines)
    
    @staticmethod
    def format_evaluation_details(
        round_num: int,
        a_score: Optional[float],
        b_score: Optional[float],
        judge_evaluation: str,
        best_solution: Optional[str],
        overall_score: float,
        reason: str
    ) -> str:
        """
        格式化裁判评分详情
        
        参数:
            round_num: 轮次
            a_score: A方案评分
            b_score: B方案评分
            judge_evaluation: 裁判原始评价
            best_solution: 最佳方案
            overall_score: 综合评分
            reason: 评判理由
        
        返回:
            格式化后的评分详情字符串
        """
        lines = [
            OutputFormatter.format_section("裁判评分详情", ""),
            f"\n>>> 第 {round_num} 轮评分结果：",
            OutputFormatter.SUB_SECTION_SEPARATOR,
        ]
        
        # 添加各方案评分
        if a_score is not None:
            lines.append(f"  • 方案A评分：{a_score}/10")
        else:
            lines.append(f"  • 方案A评分：未评分")
        
        if b_score is not None:
            lines.append(f"  • 方案B评分：{b_score}/10")
        else:
            lines.append(f"  • 方案B评分：未评分")
        
        # 添加最佳方案信息
        lines.append("")
        lines.append(f"综合评分：{overall_score}/10")
        
        # 确定更优方案
        if a_score is not None and b_score is not None:
            if a_score > b_score:
                lines.append(f"更优方案：A (评分差: +{a_score - b_score:.1f})")
            elif b_score > a_score:
                lines.append(f"更优方案：B (评分差: +{b_score - a_score:.1f})")
            else:
                lines.append(f"更优方案：A和B评分相同")
        
        # 添加评判理由
        lines.append("")
        lines.append("评判理由：")
        lines.append(OutputFormatter.SUB_SECTION_SEPARATOR)
        lines.append(reason)
        
        return "\n".join(lines)
    
    @staticmethod
    def format_round_summary(round_data: DiscussionRound) -> str:
        """
        格式化单轮讨论摘要
        
        参数:
            round_data: 讨论轮次数据
        
        返回:
            格式化后的轮次摘要字符串
        """
        lines = [
            f"\n第 {round_data.round_num} 轮讨论摘要：",
            OutputFormatter.SUB_SECTION_SEPARATOR,
        ]
        
        # 添加方案摘要
        for agent_name, proposal in round_data.agents_proposals.items():
            # 取前100个字符作为摘要
            summary = proposal[:100] + "..." if len(proposal) > 100 else proposal
            lines.append(f"  • {agent_name} 方案摘要：{summary}")
        
        # 添加评分信息
        if round_data.judge_evaluation:
            if round_data.a_score is not None:
                lines.append(f"  • A评分：{round_data.a_score}/10")
            if round_data.b_score is not None:
                lines.append(f"  • B评分：{round_data.b_score}/10")
            
            # 确定更优方案
            if round_data.a_score is not None and round_data.b_score is not None:
                if round_data.a_score > round_data.b_score:
                    lines.append(f"  • 更优：A")
                elif round_data.b_score > round_data.a_score:
                    lines.append(f"  • 更优：B")
                else:
                    lines.append(f"  • 平局")
        
        return "\n".join(lines)
    
    @staticmethod
    def format_discussion_summary(session: DiscussionSession) -> str:
        """
        格式化整个讨论过程的摘要
        
        参数:
            session: 讨论会话
        
        返回:
            格式化后的讨论摘要字符串
        """
        lines = [
            OutputFormatter.format_header("讨论过程摘要"),
            f"\n讨论问题：{session.problem}",
            f"讨论轮数：{len(session.rounds)} 轮（配置：{session.max_rounds} 轮）",
            OutputFormatter.SECTION_SEPARATOR,
        ]
        
        # 添加每轮摘要
        for round_data in session.rounds:
            lines.append(OutputFormatter.format_round_summary(round_data))
        
        return "\n".join(lines)
    
    @staticmethod
    def format_final_conclusion(
        session: DiscussionSession,
        best_solution: str
    ) -> str:
        """
        格式化最终结论
        
        参数:
            session: 讨论会话
            best_solution: 最佳方案
        
        返回:
            格式化后的最终结论字符串
        """
        lines = [
            "",
            OutputFormatter.format_header("最终结论"),
        ]
        
        # 添加最佳方案信息
        if session.best_round is not None:
            lines.append(f"\n最佳方案来自：第 {session.best_round} 轮")
        
        if session.best_agent is not None:
            lines.append(f"最佳方案提交者：智能体 {session.best_agent}")
        
        if session.best_score is not None:
            lines.append(f"最佳方案评分：{session.best_score}/10")
        
        # 添加评分趋势分析
        if len(session.rounds) > 1:
            scores = []
            for round_data in session.rounds[1:]:  # 从第2轮开始有评分
                if round_data.a_score is not None and round_data.b_score is not None:
                    max_score = max(round_data.a_score, round_data.b_score)
                    scores.append((round_data.round_num, max_score))
            
            if scores:
                lines.append("\n评分趋势分析：")
                lines.append(OutputFormatter.SUB_SECTION_SEPARATOR)
                
                # 检查评分是否呈上升趋势
                if len(scores) > 1:
                    first_score = scores[0][1]
                    last_score = scores[-1][1]
                    if last_score > first_score:
                        lines.append(f"  • 评分趋势：上升（从 {first_score} 到 {last_score}）")
                    elif last_score < first_score:
                        lines.append(f"  • 评分趋势：下降（从 {first_score} 到 {last_score}）")
                    else:
                        lines.append(f"  • 评分趋势：平稳（{first_score}）")
                
                # 找出最高分和最低分
                max_score_round = max(scores, key=lambda x: x[1])
                min_score_round = min(scores, key=lambda x: x[1])
                
                lines.append(f"  • 最高分：{max_score_round[1]}/10（第 {max_score_round[0]} 轮）")
                lines.append(f"  • 最低分：{min_score_round[1]}/10（第 {min_score_round[0]} 轮）")
        
        # 添加最佳方案
        lines.append(OutputFormatter.format_section("最佳解决方案", best_solution))
        
        return "\n".join(lines)
    
    @staticmethod
    def format_error_message(error_type: str, error_message: str) -> str:
        """
        格式化错误消息
        
        参数:
            error_type: 错误类型
            error_message: 错误消息
        
        返回:
            格式化后的错误消息字符串
        """
        lines = [
            OutputFormatter.format_header("错误"),
            f"\n错误类型：{error_type}",
            f"错误详情：{error_message}",
            OutputFormatter.SEPARATOR_LINE,
        ]
        
        return "\n".join(lines)
    
    @staticmethod
    def format_success_message(message: str) -> str:
        """
        格式化成功消息
        
        参数:
            message: 成功消息
        
        返回:
            格式化后的成功消息字符串
        """
        lines = [
            "",
            OutputFormatter.SEPARATOR_LINE,
            "✓ 操作成功".center(70),
            OutputFormatter.SEPARATOR_LINE,
            message.center(70),
            OutputFormatter.SEPARATOR_LINE,
        ]
        
        return "\n".join(lines)
