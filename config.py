import os
import logging
from dotenv import load_dotenv
from typing import Optional, Dict, List

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('app.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'multi-agent-discussion-secret-key')
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')
    DEBUG = FLASK_ENV == 'development'
    
    QWEN_API_KEY = os.getenv('QWEN_API_KEY', '')
    DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', '')
    
    MAX_ROUNDS = int(os.getenv('MAX_ROUNDS', '5'))
    OUTPUT_DIR = os.getenv('OUTPUT_DIR', 'output')
    
    @classmethod
    def validate_api_keys(cls) -> Dict[str, List[str]]:
        errors = []
        warnings = []
        
        if not cls.QWEN_API_KEY:
            errors.append("QWEN_API_KEY 未配置 - 智能体A和裁判将无法工作")
        
        if not cls.DEEPSEEK_API_KEY:
            errors.append("DEEPSEEK_API_KEY 未配置 - 智能体B将无法工作")
        
        if not os.path.exists(cls.OUTPUT_DIR):
            try:
                os.makedirs(cls.OUTPUT_DIR)
                warnings.append(f"输出目录 {cls.OUTPUT_DIR} 已自动创建")
            except Exception as e:
                errors.append(f"无法创建输出目录 {cls.OUTPUT_DIR}: {str(e)}")
        
        return {
            "errors": errors,
            "warnings": warnings
        }
    
    @classmethod
    def check_environment(cls) -> Dict:
        validation = cls.validate_api_keys()
        
        return {
            "status": "ready" if len(validation["errors"]) == 0 else "error",
            "errors": validation["errors"],
            "warnings": validation["warnings"],
            "config": {
                "max_rounds": cls.MAX_ROUNDS,
                "output_dir": cls.OUTPUT_DIR,
                "debug": cls.DEBUG,
                "agents_available": {
                    "A": bool(cls.QWEN_API_KEY),
                    "B": bool(cls.DEEPSEEK_API_KEY),
                    "C": bool(cls.QWEN_API_KEY)
                }
            }
        }
