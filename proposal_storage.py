from models import DiscussionRound
import json
from typing import List, Dict, Optional


class ProposalStorage:
    """方案存储和版本追踪"""
    
    def __init__(self, session_file: str = "output/discussion_session.json"):
        self.session_file = session_file
        self.proposals_history: List[Dict] = []
    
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
    
    def _persist_to_file(self):
        """将方案历史持久化到文件"""
        with open(self.session_file, 'w', encoding='utf-8') as f:
            json.dump(self.proposals_history, f, ensure_ascii=False, indent=2)
    
    def load_proposals(self) -> List[Dict]:
        """从文件加载方案历史"""
        try:
            with open(self.session_file, 'r', encoding='utf-8') as f:
                self.proposals_history = json.load(f)
            return self.proposals_history
        except FileNotFoundError:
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