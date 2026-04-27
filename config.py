# -*- coding: utf-8 -*-
import os
import sys
import io
import codecs
import logging
from dotenv import load_dotenv
from typing import Optional, Dict, List

os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['PYTHONLEGACYWINDOWSSTDIO'] = '0'

def setup_utf8_encoding():
    if sys.platform == 'win32':
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, io.UnsupportedOperation):
            if hasattr(sys.stdout, 'buffer'):
                sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, errors='replace')
                sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, errors='replace')
            else:
                sys.stdout = codecs.getwriter('utf-8')(sys.stdout, errors='replace')
                sys.stderr = codecs.getwriter('utf-8')(sys.stderr, errors='replace')

setup_utf8_encoding()

load_dotenv()


class UTF8StreamHandler(logging.StreamHandler):
    def __init__(self, stream=None):
        if stream is None:
            stream = sys.stdout
        super().__init__(stream)
    
    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            
            try:
                if hasattr(stream, 'buffer'):
                    encoded_msg = (msg + self.terminator).encode('utf-8', errors='replace')
                    stream.buffer.write(encoded_msg)
                else:
                    stream.write(msg + self.terminator)
                self.flush()
            except (UnicodeEncodeError, TypeError):
                safe_msg = msg.encode('ascii', errors='replace').decode('ascii')
                stream.write(safe_msg + self.terminator)
                self.flush()
        except Exception:
            self.handleError(record)


def setup_logging():
    logger_instance = logging.getLogger()
    logger_instance.setLevel(logging.INFO)
    
    for handler in logger_instance.handlers[:]:
        logger_instance.removeHandler(handler)
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    stream_handler = UTF8StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)
    logger_instance.addHandler(stream_handler)
    
    file_handler = logging.FileHandler('app.log', encoding='utf-8', mode='a')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    logger_instance.addHandler(file_handler)
    
    return logger_instance


logger = setup_logging()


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
