from models import DiscussionRound
import json
import os
import glob
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class StorageConfig:
    """存储配置类"""
    
    # 默认配置
    DEFAULT_OUTPUT_DIR = "output"
    DEFAULT_MAX_FILES = 20  # 默认最多保留20个历史文件
    DEFAULT_MAX_DAYS = 30   # 默认最多保留30天的文件
    DEFAULT_FILE_PREFIX = "discussion_session_"
    DEFAULT_FILE_EXTENSION = ".json"
    
    def __init__(
        self,
        output_dir: str = None,
        max_files: int = None,
        max_days: int = None,
        file_prefix: str = None,
        file_extension: str = None,
        auto_cleanup: bool = True
    ):
        """
        初始化存储配置
        
        参数:
            output_dir: 输出目录
            max_files: 最大保留文件数
            max_days: 最大保留天数
            file_prefix: 文件名前缀
            file_extension: 文件扩展名
            auto_cleanup: 是否自动清理冗余文件
        """
        self.output_dir = output_dir or self.DEFAULT_OUTPUT_DIR
        self.max_files = max_files or self.DEFAULT_MAX_FILES
        self.max_days = max_days or self.DEFAULT_MAX_DAYS
        self.file_prefix = file_prefix or self.DEFAULT_FILE_PREFIX
        self.file_extension = file_extension or self.DEFAULT_FILE_EXTENSION
        self.auto_cleanup = auto_cleanup
        
        # 验证配置
        self._validate_config()
    
    def _validate_config(self):
        """验证配置的有效性"""
        # 验证 max_files
        if self.max_files < 1:
            logger.warning(f"max_files ({self.max_files}) 小于1，已重置为默认值 {self.DEFAULT_MAX_FILES}")
            self.max_files = self.DEFAULT_MAX_FILES
        
        # 验证 max_days
        if self.max_days < 1:
            logger.warning(f"max_days ({self.max_days}) 小于1，已重置为默认值 {self.DEFAULT_MAX_DAYS}")
            self.max_days = self.DEFAULT_MAX_DAYS
        
        # 确保输出目录存在
        os.makedirs(self.output_dir, exist_ok=True)
        logger.info(f"输出目录已设置为: {os.path.abspath(self.output_dir)}")
    
    def generate_session_filename(self, timestamp: datetime = None) -> str:
        """
        生成会话文件名
        
        参数:
            timestamp: 时间戳（可选，默认为当前时间）
        
        返回:
            完整的文件路径
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
        filename = f"{self.file_prefix}{timestamp_str}{self.file_extension}"
        
        return os.path.join(self.output_dir, filename)


class ProposalStorage:
    """方案存储和版本追踪"""
    
    def __init__(
        self,
        session_file: str = None,
        output_dir: str = None,
        max_files: int = None,
        max_days: int = None,
        auto_cleanup: bool = True
    ):
        """
        初始化方案存储
        
        参数:
            session_file: 会话文件路径（可选，若不指定则自动生成）
            output_dir: 输出目录
            max_files: 最大保留文件数
            max_days: 最大保留天数
            auto_cleanup: 是否自动清理冗余文件
        """
        # 创建存储配置
        self.config = StorageConfig(
            output_dir=output_dir,
            max_files=max_files,
            max_days=max_days,
            auto_cleanup=auto_cleanup
        )
        
        # 设置会话文件
        if session_file:
            # 确保文件在输出目录中
            if not os.path.isabs(session_file):
                session_file = os.path.join(self.config.output_dir, session_file)
            self.session_file = session_file
        else:
            # 自动生成文件名
            self.session_file = self.config.generate_session_filename()
        
        self.proposals_history: List[Dict] = []
        
        # 自动清理冗余文件
        if self.config.auto_cleanup:
            self._cleanup_old_files()
        
        logger.info(f"方案存储已初始化，文件: {self.session_file}")
    
    def _cleanup_old_files(self):
        """
        清理旧的会话文件
        按创建时间和文件数量进行清理
        """
        logger.info("开始清理冗余记录...")
        
        # 查找所有匹配的文件
        file_pattern = os.path.join(
            self.config.output_dir,
            f"{self.config.file_prefix}*{self.config.file_extension}"
        )
        files = glob.glob(file_pattern)
        
        if not files:
            logger.info("没有找到需要清理的文件")
            return
        
        # 按修改时间排序（最新的在前）
        files_with_time = []
        for file_path in files:
            try:
                mtime = os.path.getmtime(file_path)
                files_with_time.append((file_path, mtime))
            except OSError as e:
                logger.warning(f"无法获取文件时间 {file_path}: {e}")
        
        # 按时间排序（最新的在前）
        files_with_time.sort(key=lambda x: x[1], reverse=True)
        
        # 1. 按文件数量清理
        files_to_delete = []
        if len(files_with_time) > self.config.max_files:
            files_to_delete = files_with_time[self.config.max_files:]
            logger.info(f"按数量限制，需要删除 {len(files_to_delete)} 个文件")
        
        # 2. 按时间清理
        current_time = datetime.now().timestamp()
        max_age_seconds = self.config.max_days * 24 * 60 * 60
        
        for file_path, mtime in files_with_time:
            if file_path not in [f[0] for f in files_to_delete]:
                age_seconds = current_time - mtime
                if age_seconds > max_age_seconds:
                    files_to_delete.append((file_path, mtime))
                    logger.info(f"按时间限制，需要删除文件: {file_path}")
        
        # 执行删除
        deleted_count = 0
        for file_path, _ in files_to_delete:
            try:
                # 不删除当前正在使用的文件
                if os.path.abspath(file_path) != os.path.abspath(self.session_file):
                    os.remove(file_path)
                    logger.info(f"已删除文件: {file_path}")
                    deleted_count += 1
            except OSError as e:
                logger.error(f"删除文件失败 {file_path}: {e}")
        
        logger.info(f"清理完成，共删除 {deleted_count} 个文件")
    
    def save_proposal(self, round_data: DiscussionRound):
        """保存讨论轮次的方案"""
        round_info = {
            "round_num": round_data.round_num,
            "problem": round_data.problem,
            "agents_proposals": round_data.agents_proposals.copy(),
            "judge_evaluation": round_data.judge_evaluation,
            "a_score": round_data.a_score,
            "b_score": round_data.b_score,
            "timestamp": round_data.timestamp.isoformat()
        }
        
        self.proposals_history.append(round_info)
        self._persist_to_file()
        
        logger.info(f"已保存第 {round_data.round_num} 轮方案")
    
    def _persist_to_file(self):
        """将方案历史持久化到文件"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.session_file), exist_ok=True)
            
            with open(self.session_file, 'w', encoding='utf-8') as f:
                json.dump(self.proposals_history, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"已持久化到文件: {self.session_file}")
        except Exception as e:
            logger.error(f"持久化到文件失败: {e}")
            raise
    
    def load_proposals(self) -> List[Dict]:
        """从文件加载方案历史"""
        try:
            with open(self.session_file, 'r', encoding='utf-8') as f:
                self.proposals_history = json.load(f)
            logger.info(f"已从文件加载 {len(self.proposals_history)} 条记录")
            return self.proposals_history
        except FileNotFoundError:
            logger.warning(f"文件不存在: {self.session_file}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            return []
    
    def get_proposal_by_round(self, round_num: int) -> Optional[Dict]:
        """根据轮次获取方案"""
        for proposal in self.proposals_history:
            if proposal["round_num"] == round_num:
                return proposal
        return None
    
    def get_all_proposals(self) -> List[Dict]:
        """获取所有方案"""
        return self.proposals_history
    
    def get_latest_proposals(self) -> Optional[Dict]:
        """获取最新一轮的方案"""
        if self.proposals_history:
            return self.proposals_history[-1]
        return None
    
    def get_storage_stats(self) -> Dict:
        """
        获取存储统计信息
        
        返回:
            包含存储统计信息的字典
        """
        stats = {
            "session_file": self.session_file,
            "output_dir": self.config.output_dir,
            "total_rounds": len(self.proposals_history),
            "max_files": self.config.max_files,
            "max_days": self.config.max_days,
        }
        
        # 计算文件大小
        if os.path.exists(self.session_file):
            stats["file_size_bytes"] = os.path.getsize(self.session_file)
            stats["file_size_kb"] = round(stats["file_size_bytes"] / 1024, 2)
        
        return stats
    
    def export_to_markdown(self, output_file: str = None) -> str:
        """
        导出讨论记录为Markdown格式
        
        参数:
            output_file: 输出文件路径（可选）
        
        返回:
            生成的Markdown内容
        """
        if not self.proposals_history:
            logger.warning("没有可导出的讨论记录")
            return ""
        
        # 构建Markdown内容
        lines = [
            "# 多智能体讨论记录",
            "",
            f"> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"> 讨论轮数: {len(self.proposals_history)}",
            "",
            "---",
            "",
        ]
        
        # 添加每轮讨论
        for round_info in self.proposals_history:
            round_num = round_info["round_num"]
            problem = round_info["problem"]
            timestamp = round_info["timestamp"]
            
            lines.append(f"## 第 {round_num} 轮讨论")
            lines.append("")
            lines.append(f"- **问题**: {problem}")
            lines.append(f"- **时间**: {timestamp}")
            lines.append("")
            
            # 添加各智能体的方案
            for agent_name, proposal in round_info["agents_proposals"].items():
                lines.append(f"### 智能体 {agent_name} 的方案")
                lines.append("")
                lines.append(proposal)
                lines.append("")
            
            # 添加裁判评价
            if round_info.get("judge_evaluation"):
                lines.append("### 裁判评价")
                lines.append("")
                lines.append(round_info["judge_evaluation"])
                lines.append("")
                
                # 添加评分
                if round_info.get("a_score") is not None:
                    lines.append(f"- **A方案评分**: {round_info['a_score']}/10")
                if round_info.get("b_score") is not None:
                    lines.append(f"- **B方案评分**: {round_info['b_score']}/10")
                lines.append("")
            
            lines.append("---")
            lines.append("")
        
        # 合并内容
        markdown_content = "\n".join(lines)
        
        # 保存到文件
        if output_file:
            try:
                os.makedirs(os.path.dirname(output_file), exist_ok=True)
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(markdown_content)
                logger.info(f"已导出Markdown文件: {output_file}")
            except Exception as e:
                logger.error(f"导出Markdown文件失败: {e}")
        
        return markdown_content