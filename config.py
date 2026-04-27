# -*- coding: utf-8 -*-
import os
import sys
import io
import logging
from dotenv import load_dotenv
from typing import Optional, Dict, List

os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['PYTHONLEGACYWINDOWSSTDIO'] = '0'


def setup_utf8_encoding():
    if sys.platform == 'win32':
        try:
            if hasattr(sys.stdout, 'reconfigure'):
                sys.stdout.reconfigure(encoding='utf-8', errors='replace')
                sys.stderr.reconfigure(encoding='utf-8', errors='replace')
            else:
                if hasattr(sys.stdout, 'buffer'):
                    sys.stdout = io.TextIOWrapper(
                        sys.stdout.buffer,
                        encoding='utf-8',
                        errors='replace',
                        line_buffering=True
                    )
                    sys.stderr = io.TextIOWrapper(
                        sys.stderr.buffer,
                        encoding='utf-8',
                        errors='replace',
                        line_buffering=True
                    )
        except Exception:
            pass


setup_utf8_encoding()

load_dotenv()


class UTF8SafeFormatter(logging.Formatter):
    def format(self, record):
        try:
            return super().format(record)
        except UnicodeEncodeError:
            try:
                record.msg = record.msg.encode('ascii', errors='replace').decode('ascii')
                return super().format(record)
            except:
                return str(record)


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
                stream.write(msg + self.terminator)
                self.flush()
            except UnicodeEncodeError:
                safe_msg = msg.encode('ascii', errors='replace').decode('ascii')
                stream.write(safe_msg + self.terminator)
                self.flush()
            except Exception:
                try:
                    if hasattr(stream, 'buffer'):
                        encoded = (msg + self.terminator).encode('utf-8', errors='replace')
                        stream.buffer.write(encoded)
                        self.flush()
                except:
                    pass
        except Exception:
            try:
                self.handleError(record)
            except:
                pass


class UTF8FileHandler(logging.FileHandler):
    def __init__(self, filename, mode='a', encoding='utf-8', delay=False):
        super().__init__(filename, mode, encoding, delay)


def setup_logging():
    logger_instance = logging.getLogger()
    logger_instance.setLevel(logging.INFO)
    
    for handler in logger_instance.handlers[:]:
        logger_instance.removeHandler(handler)
    
    formatter = UTF8SafeFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    stream_handler = UTF8StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)
    logger_instance.addHandler(stream_handler)
    
    try:
        file_handler = UTF8FileHandler('app.log', mode='a', encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        logger_instance.addHandler(file_handler)
    except Exception:
        pass
    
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
