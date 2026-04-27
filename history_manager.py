import os
import json
from datetime import datetime
from typing import List, Dict, Optional
from config import logger, Config


class HistoryManager:
    def __init__(self, history_dir: str = None):
        self.history_dir = history_dir or Config.OUTPUT_DIR
        
    def _ensure_history_dir(self):
        if not os.path.exists(self.history_dir):
            os.makedirs(self.history_dir, exist_ok=True)
    
    def list_all_sessions(self, limit: int = None) -> List[Dict]:
        self._ensure_history_dir()
        
        sessions = []
        if not os.path.exists(self.history_dir):
            return sessions
        
        for filename in os.listdir(self.history_dir):
            if filename.startswith("discussion_session_") and filename.endswith(".json"):
                filepath = os.path.join(self.history_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    session_info = {
                        "filename": filename,
                        "filepath": filepath,
                        "problem": data.get("problem", ""),
                        "max_rounds": data.get("max_rounds", 0),
                        "total_rounds": len(data.get("rounds", [])),
                        "best_score": data.get("best_score"),
                        "created_at": self._extract_timestamp(filename),
                        "file_size": os.path.getsize(filepath)
                    }
                    sessions.append(session_info)
                except Exception as e:
                    logger.error(f"读取会话文件 {filename} 出错: {str(e)}")
        
        sessions.sort(key=lambda x: x["created_at"] or "", reverse=True)
        
        if limit:
            sessions = sessions[:limit]
        
        return sessions
    
    def get_session(self, filename: str) -> Optional[Dict]:
        self._ensure_history_dir()
        
        filepath = os.path.join(self.history_dir, filename)
        if not os.path.exists(filepath):
            filepath = filename
            if not os.path.exists(filepath):
                return None
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"读取会话文件 {filename} 出错: {str(e)}")
            return None
    
    def delete_session(self, filename: str) -> bool:
        self._ensure_history_dir()
        
        filepath = os.path.join(self.history_dir, filename)
        if not os.path.exists(filepath):
            filepath = filename
            if not os.path.exists(filepath):
                return False
        
        try:
            os.remove(filepath)
            logger.info(f"已删除会话文件: {filepath}")
            return True
        except Exception as e:
            logger.error(f"删除会话文件 {filename} 出错: {str(e)}")
            return False
    
    def export_session_to_markdown(self, filename: str) -> str:
        session = self.get_session(filename)
        if not session:
            return ""
        
        lines = []
        
        lines.append(f"# 多智能体讨论报告\n")
        lines.append(f"## 基本信息\n")
        lines.append(f"- **讨论问题**: {session.get('problem', '未知')}")
        lines.append(f"- **最大轮数**: {session.get('max_rounds', 0)}")
        lines.append(f"- **实际轮数**: {len(session.get('rounds', []))}")
        lines.append(f"- **最佳评分**: {session.get('best_score', 'N/A')}/10")
        lines.append("\n")
        
        lines.append(f"## 讨论过程\n")
        lines.append("---\n\n")
        
        for round_data in session.get('rounds', []):
            round_num = round_data.get('round_num', 0)
            lines.append(f"### 第 {round_num} 轮讨论\n\n")
            
            a_proposal = round_data.get('agents_proposals', {}).get('A', '')
            if a_proposal:
                lines.append(f"#### 智能体A的方案\n")
                lines.append(a_proposal)
                lines.append("\n\n")
            
            b_proposal = round_data.get('agents_proposals', {}).get('B', '')
            if b_proposal:
                lines.append(f"#### 智能体B的方案\n")
                lines.append(b_proposal)
                lines.append("\n\n")
            
            judge_eval = round_data.get('judge_evaluation')
            if judge_eval:
                lines.append(f"#### 裁判评价\n")
                lines.append(judge_eval)
                lines.append("\n\n")
            
            a_score = round_data.get('a_score')
            b_score = round_data.get('b_score')
            if a_score is not None or b_score is not None:
                lines.append(f"**评分**: ")
                if a_score is not None:
                    lines.append(f"A: {a_score}/10")
                if a_score is not None and b_score is not None:
                    lines.append(" | ")
                if b_score is not None:
                    lines.append(f"B: {b_score}/10")
                lines.append("\n\n")
            
            lines.append("---\n\n")
        
        lines.append(f"## 最终结果\n\n")
        
        best_solution = session.get('best_solution')
        if best_solution:
            lines.append(f"### 最佳解决方案\n")
            lines.append(best_solution)
            lines.append("\n\n")
        
        lines.append(f"**最佳评分**: {session.get('best_score', 'N/A')}/10\n")
        
        return "\n".join(lines)
    
    def _extract_timestamp(self, filename: str) -> Optional[str]:
        import re
        
        match = re.search(r'discussion_session_(\d{8}_\d{6})\.json', filename)
        if match:
            timestamp_str = match.group(1)
            try:
                dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                return dt.isoformat()
            except:
                pass
        
        return None
    
    def get_statistics(self) -> Dict:
        sessions = self.list_all_sessions()
        
        total_sessions = len(sessions)
        total_rounds = sum(s.get("total_rounds", 0) for s in sessions)
        
        scores = [s.get("best_score") for s in sessions if s.get("best_score") is not None]
        avg_score = sum(scores) / len(scores) if scores else None
        max_score = max(scores) if scores else None
        min_score = min(scores) if scores else None
        
        return {
            "total_sessions": total_sessions,
            "total_rounds": total_rounds,
            "score_stats": {
                "average": avg_score,
                "max": max_score,
                "min": min_score,
                "count": len(scores)
            }
        }
