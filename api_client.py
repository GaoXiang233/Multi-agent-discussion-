import os
import time
import openai
import logging
from typing import Dict, Optional
from dotenv import load_dotenv
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    retry_if_result,
    RetryError
)
from models import AgentConfig

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class APIError(Exception):
    """自定义API错误异常"""
    pass


class APIConfigError(APIError):
    """API配置错误"""
    pass


class APIRateLimitError(APIError):
    """API速率限制错误"""
    pass


class APITimeoutError(APIError):
    """API超时错误"""
    pass


class APIAuthenticationError(APIError):
    """API认证错误"""
    pass


class APIClient:
    """API客户端管理类"""
    
    @staticmethod
    def get_qwen_client(api_key: str):
        """获取Qwen API客户端"""
        if not api_key or api_key.strip() == "":
            raise APIConfigError("Qwen API密钥不能为空")
        
        # 使用OpenAI兼容接口
        client = openai.OpenAI(
            api_key=api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            timeout=60.0  # 设置超时时间
        )
        return client

    @staticmethod
    def get_deepseek_client(api_key: str):
        """获取DeepSeek API客户端"""
        if not api_key or api_key.strip() == "":
            raise APIConfigError("DeepSeek API密钥不能为空")
        
        client = openai.OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
            timeout=60.0  # 设置超时时间
        )
        return client


class ModelManager:
    """模型管理类"""
    
    # 配置参数
    MAX_RETRY_ATTEMPTS = 3
    RETRY_WAIT_MIN = 2
    RETRY_WAIT_MAX = 10
    REQUEST_TIMEOUT = 60.0
    TEMPERATURE = 0.7
    MAX_TOKENS = 4096
    
    def __init__(self):
        self.agents = self._initialize_agents()
    
    def _initialize_agents(self) -> Dict[str, AgentConfig]:
        """初始化智能体配置"""
        agents = {}
        
        # 初始化Qwen-Max (作为A讨论者)
        qwen_api_key = os.getenv("QWEN_API_KEY")
        if qwen_api_key and qwen_api_key.strip() != "":
            # 移除可能的引号
            qwen_api_key = qwen_api_key.strip().strip('"').strip("'")
            agents["A"] = AgentConfig("A", qwen_api_key, "qwen-max")
            # 初始化Qwen-Turbo (作为C裁判)
            agents["C"] = AgentConfig("C", qwen_api_key, "qwen-turbo")
            logger.info(f"已初始化 Qwen 模型 (A和C智能体)")
        else:
            logger.warning("QWEN_API_KEY 未配置或为空")
        
        # 初始化DeepSeek (作为B讨论者)
        deepseek_api_key = os.getenv("DEEPSEEK_API_KEY")
        if deepseek_api_key and deepseek_api_key.strip() != "":
            # 移除可能的引号
            deepseek_api_key = deepseek_api_key.strip().strip('"').strip("'")
            agents["B"] = AgentConfig("B", deepseek_api_key, "deepseek-chat")
            logger.info(f"已初始化 DeepSeek 模型 (B智能体)")
        else:
            logger.warning("DEEPSEEK_API_KEY 未配置或为空")
        
        return agents
    
    def get_agent(self, name: str) -> AgentConfig:
        """获取指定名称的智能体配置"""
        if name not in self.agents:
            raise ValueError(f"未知的智能体: {name}")
        return self.agents[name]
    
    def _get_client(self, agent_config: AgentConfig):
        """根据模型类型获取对应的客户端"""
        if "qwen" in agent_config.model:
            return APIClient.get_qwen_client(agent_config.api_key)
        elif "deepseek" in agent_config.model:
            return APIClient.get_deepseek_client(agent_config.api_key)
        else:
            raise ValueError(f"不支持的模型: {agent_config.model}")
    
    def _should_retry(self, response):
        """判断是否需要重试"""
        # 如果响应是None或包含错误信息，需要重试
        if response is None:
            return True
        if isinstance(response, str) and response.startswith("错误:"):
            return True
        return False
    
    def _handle_exception(self, e: Exception, attempt: int) -> str:
        """处理异常并返回错误信息"""
        error_msg = f"调用模型时出错 (尝试 {attempt}/{self.MAX_RETRY_ATTEMPTS}): {str(e)}"
        logger.error(error_msg)
        
        # 分类处理不同类型的异常
        if isinstance(e, openai.APIConnectionError):
            return f"错误: 网络连接失败 - {str(e)}"
        elif isinstance(e, openai.APITimeoutError):
            return f"错误: 请求超时 - {str(e)}"
        elif isinstance(e, openai.AuthenticationError):
            return f"错误: 认证失败，请检查API密钥 - {str(e)}"
        elif isinstance(e, openai.RateLimitError):
            return f"错误: 请求频率超限，请稍后重试 - {str(e)}"
        elif isinstance(e, openai.APIError):
            return f"错误: API服务异常 - {str(e)}"
        else:
            return f"错误: {str(e)}"
    
    def call_model(self, agent_config: AgentConfig, prompt: str) -> str:
        """
        调用模型生成响应（带重试机制）
        
        支持的重试场景：
        - 网络错误
        - 请求超时
        - 速率限制
        - 服务器错误
        
        不重试的场景：
        - 认证错误（需要用户检查API密钥）
        - 无效请求（参数错误）
        """
        logger.info(f"调用模型 {agent_config.model} 生成响应...")
        
        for attempt in range(1, self.MAX_RETRY_ATTEMPTS + 1):
            try:
                # 获取客户端
                client = self._get_client(agent_config)
                
                # 调用API
                response = client.chat.completions.create(
                    model=agent_config.model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ],
                    temperature=self.TEMPERATURE,
                    max_tokens=self.MAX_TOKENS
                )
                
                # 检查响应是否有效
                if response and response.choices and len(response.choices) > 0:
                    content = response.choices[0].message.content
                    if content:
                        result = content.strip()
                        logger.info(f"模型 {agent_config.model} 响应成功 (长度: {len(result)} 字符)")
                        return result
                
                # 如果响应无效，准备重试
                error_msg = f"模型 {agent_config.model} 返回空响应"
                logger.warning(error_msg)
                
                # 如果不是最后一次尝试，等待后重试
                if attempt < self.MAX_RETRY_ATTEMPTS:
                    wait_time = min(self.RETRY_WAIT_MIN * (2 ** (attempt - 1)), self.RETRY_WAIT_MAX)
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    return f"错误: {error_msg}"
                    
            except Exception as e:
                # 处理异常
                error_result = self._handle_exception(e, attempt)
                
                # 对于某些错误，不应该重试
                if isinstance(e, (openai.AuthenticationError, openai.BadRequestError)):
                    logger.error(f"不可重试的错误，停止调用: {str(e)}")
                    return error_result
                
                # 如果不是最后一次尝试，等待后重试
                if attempt < self.MAX_RETRY_ATTEMPTS:
                    wait_time = min(self.RETRY_WAIT_MIN * (2 ** (attempt - 1)), self.RETRY_WAIT_MAX)
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    # 最后一次尝试失败，返回错误信息
                    return error_result
        
        # 理论上不应该执行到这里
        return "错误: 调用模型失败，已达到最大重试次数"