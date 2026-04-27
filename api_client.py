import os
import sys
import time
import openai
import logging
import traceback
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

# 设置编码环境 - 解决 Windows 系统的 ASCII 编码问题
# 优先设置环境变量
os.environ['PYTHONIOENCODING'] = 'utf-8'

# 尝试设置标准输出编码
if sys.platform.startswith('win'):
    try:
        # 对于 Python 3.7+，可以使用 sys.stdout.reconfigure
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        try:
            # 备用方法：使用 codecs 模块
            import codecs
            sys.stdout = codecs.getwriter('utf-8')(sys.stdout.detach())
            sys.stderr = codecs.getwriter('utf-8')(sys.stderr.detach())
        except Exception:
            pass  # 如果所有方法都失败，继续使用默认设置

# 加载环境变量
load_dotenv()

# 配置日志 - 使用 UTF-8 编码
class UTF8FileHandler(logging.StreamHandler):
    """UTF-8 编码的日志处理器"""
    def __init__(self, stream=None):
        super().__init__(stream)
        self.encoding = 'utf-8'

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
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
    
    def _handle_exception(self, e: Exception, attempt: int, prompt: str = None) -> str:
        """
        处理异常并返回详细的错误信息
        
        参数:
            e: 异常对象
            attempt: 当前尝试次数
            prompt: 可选的提示词，用于调试
        
        返回:
            格式化的错误信息字符串
        """
        # 记录完整的异常堆栈跟踪
        stack_trace = traceback.format_exc()
        
        # 构建详细的错误信息
        error_details = [
            f"=" * 70,
            f"【错误详情 - 尝试 {attempt}/{self.MAX_RETRY_ATTEMPTS}】",
            f"=" * 70,
            f"异常类型: {type(e).__name__}",
            f"异常消息: {str(e)}",
            f"",
        ]
        
        # 添加提示词相关信息（如果提供）
        if prompt:
            # 只显示提示词的前100个字符和后100个字符，避免输出过长
            if len(prompt) > 200:
                prompt_preview = prompt[:100] + "..." + prompt[-100:]
            else:
                prompt_preview = prompt
            error_details.extend([
                f"提示词预览:",
                f"{prompt_preview}",
                f"提示词长度: {len(prompt)} 字符",
                f"",
            ])
        
        # 添加系统信息
        error_details.extend([
            f"系统信息:",
            f"  - 操作系统: {sys.platform}",
            f"  - Python版本: {sys.version}",
            f"  - 默认编码: {sys.getdefaultencoding()}",
            f"  - 标准输出编码: {getattr(sys.stdout, 'encoding', 'unknown')}",
            f"",
        ])
        
        # 添加异常堆栈跟踪
        error_details.extend([
            f"堆栈跟踪:",
            f"{stack_trace}",
            f"=" * 70,
        ])
        
        # 合并为完整的错误信息
        full_error_msg = "\n".join(error_details)
        
        # 记录到日志
        logger.error(full_error_msg)
        
        # 分类处理不同类型的异常，返回用户友好的错误信息
        user_error_msg = self._get_user_friendly_error(e)
        
        return user_error_msg
    
    def _get_user_friendly_error(self, e: Exception) -> str:
        """
        根据异常类型返回用户友好的错误信息
        """
        # 检查是否为编码相关错误
        error_str = str(e).lower()
        
        # 编码相关错误
        if 'ascii' in error_str and 'encode' in error_str:
            return (
                f"错误: 编码问题 - 无法处理中文字符。\n"
                f"建议解决方案:\n"
                f"1. 设置环境变量: set PYTHONIOENCODING=utf-8\n"
                f"2. 或使用 PowerShell 7+ 运行程序\n"
                f"3. 检查控制台是否支持 UTF-8 编码\n"
                f"技术详情: {str(e)}"
            )
        
        # OpenAI 相关错误
        if isinstance(e, openai.APIConnectionError):
            return (
                f"错误: 网络连接失败\n"
                f"建议解决方案:\n"
                f"1. 检查网络连接是否正常\n"
                f"2. 检查防火墙设置\n"
                f"3. 检查代理设置（如果使用代理）\n"
                f"技术详情: {str(e)}"
            )
        
        elif isinstance(e, openai.APITimeoutError):
            return (
                f"错误: 请求超时\n"
                f"建议解决方案:\n"
                f"1. 检查网络连接速度\n"
                f"2. 稍后重试\n"
                f"3. 考虑减少请求的 max_tokens 参数\n"
                f"技术详情: {str(e)}"
            )
        
        elif isinstance(e, openai.AuthenticationError):
            return (
                f"错误: 认证失败\n"
                f"建议解决方案:\n"
                f"1. 检查 API 密钥是否正确\n"
                f"2. 检查 .env 文件格式（密钥不应包含引号）\n"
                f"3. 验证 API 密钥是否有足够的权限\n"
                f"4. 检查 API 密钥是否过期\n"
                f"技术详情: {str(e)}"
            )
        
        elif isinstance(e, openai.RateLimitError):
            return (
                f"错误: 请求频率超限\n"
                f"建议解决方案:\n"
                f"1. 减少请求频率\n"
                f"2. 检查账户余额是否充足\n"
                f"3. 稍后重试（通常等待几分钟）\n"
                f"技术详情: {str(e)}"
            )
        
        elif isinstance(e, openai.BadRequestError):
            return (
                f"错误: 请求参数无效\n"
                f"建议解决方案:\n"
                f"1. 检查请求参数是否正确\n"
                f"2. 检查提示词是否包含违规内容\n"
                f"3. 检查 max_tokens 是否超出模型限制\n"
                f"技术详情: {str(e)}"
            )
        
        elif isinstance(e, openai.APIError):
            return (
                f"错误: API 服务异常\n"
                f"建议解决方案:\n"
                f"1. 稍后重试\n"
                f"2. 检查 API 服务状态\n"
                f"3. 联系技术支持\n"
                f"技术详情: {str(e)}"
            )
        
        # 其他未知错误
        else:
            return (
                f"错误: 未知错误\n"
                f"错误类型: {type(e).__name__}\n"
                f"错误详情: {str(e)}\n"
                f"建议: 请查看上方的完整错误日志以获取更多信息"
            )
    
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
        # 调试信息：记录编码和提示词信息
        logger.debug(f"调用模型 {agent_config.model} 生成响应...")
        logger.debug(f"  - 提示词长度: {len(prompt)} 字符")
        logger.debug(f"  - Python默认编码: {sys.getdefaultencoding()}")
        logger.debug(f"  - 标准输出编码: {getattr(sys.stdout, 'encoding', 'unknown')}")
        
        # 确保 prompt 是正确的字符串类型
        if not isinstance(prompt, str):
            try:
                prompt = str(prompt)
            except Exception as e:
                logger.error(f"无法将 prompt 转换为字符串: {e}")
                return f"错误: 提示词格式无效 - {str(e)}"
        
        for attempt in range(1, self.MAX_RETRY_ATTEMPTS + 1):
            try:
                # 获取客户端
                client = self._get_client(agent_config)
                
                # 调用API
                logger.debug(f"尝试 {attempt}/{self.MAX_RETRY_ATTEMPTS}: 调用 API...")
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
                # 处理异常 - 传递 prompt 以提供详细的调试信息
                error_result = self._handle_exception(e, attempt, prompt)
                
                # 对于某些错误，不应该重试
                if isinstance(e, (openai.AuthenticationError, openai.BadRequestError)):
                    logger.error(f"不可重试的错误，停止调用: {str(e)}")
                    return error_result
                
                # 对于编码错误，也不应该重试（这通常是配置问题）
                error_str = str(e).lower()
                if 'ascii' in error_str and 'encode' in error_str:
                    logger.error(f"编码错误，停止调用 - 需要配置 UTF-8 环境")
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