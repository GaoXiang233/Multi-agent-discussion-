"""
环境配置检查模块
提供启动时自动验证依赖与 API 密钥的功能
"""

import os
import sys
import logging
from typing import List, Dict, Tuple, Optional
from dotenv import load_dotenv


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EnvironmentChecker:
    """环境配置检查器"""
    
    # 必需的Python版本
    REQUIRED_PYTHON_VERSION = (3, 12)
    
    # 必需的依赖包（核心依赖）
    REQUIRED_PACKAGES = {
        "openai": "OpenAI API客户端",
        "python-dotenv": "环境变量管理",
    }
    
    # 可选但推荐的依赖包
    RECOMMENDED_PACKAGES = {
        "tenacity": "重试机制（用于API调用容错）",
    }
    
    # 必需的环境变量
    REQUIRED_ENV_VARS = {
        "QWEN_API_KEY": {
            "description": "通义千问API密钥",
            "required": True,
            "validators": [
                lambda x: len(x.strip()) > 0,
                lambda x: not x.startswith("请输入"),
                lambda x: not x.startswith("your_"),
            ]
        },
        "DEEPSEEK_API_KEY": {
            "description": "DeepSeek API密钥",
            "required": True,
            "validators": [
                lambda x: len(x.strip()) > 0,
                lambda x: not x.startswith("请输入"),
                lambda x: not x.startswith("your_"),
            ]
        },
    }
    
    def __init__(self, env_file: str = ".env"):
        """
        初始化环境检查器
        
        参数:
            env_file: 环境变量文件路径
        """
        self.env_file = env_file
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.info: List[str] = []
    
    def check_all(self) -> Tuple[bool, Dict]:
        """
        执行所有环境检查
        
        返回:
            (是否通过检查, 检查结果详情)
        """
        logger.info("开始环境配置检查...")
        
        results = {
            "python_version": None,
            "required_packages": {},
            "recommended_packages": {},
            "env_variables": {},
            "env_file_status": None,
        }
        
        # 1. 检查Python版本
        python_ok, python_info = self._check_python_version()
        results["python_version"] = python_info
        if not python_ok:
            self.errors.append(f"Python版本不满足要求: {python_info}")
        
        # 2. 检查环境文件
        env_file_ok, env_file_info = self._check_env_file()
        results["env_file_status"] = env_file_info
        if not env_file_ok:
            self.errors.append(f"环境文件问题: {env_file_info}")
        
        # 3. 加载环境变量
        load_dotenv(self.env_file)
        
        # 4. 检查必需的依赖包
        for package, description in self.REQUIRED_PACKAGES.items():
            ok, info = self._check_package(package, description)
            results["required_packages"][package] = info
            if not ok:
                self.errors.append(f"缺少必需依赖: {package} - {description}")
        
        # 5. 检查推荐的依赖包
        for package, description in self.RECOMMENDED_PACKAGES.items():
            ok, info = self._check_package(package, description)
            results["recommended_packages"][package] = info
            if not ok:
                self.warnings.append(f"缺少推荐依赖: {package} - {description}")
        
        # 6. 检查环境变量
        for var_name, var_config in self.REQUIRED_ENV_VARS.items():
            ok, info = self._check_env_variable(var_name, var_config)
            results["env_variables"][var_name] = info
            if not ok and var_config.get("required", True):
                self.errors.append(f"环境变量问题: {var_name} - {info}")
            elif not ok:
                self.warnings.append(f"环境变量警告: {var_name} - {info}")
        
        # 汇总结果
        passed = len(self.errors) == 0
        
        if passed:
            logger.info("✓ 环境配置检查通过！")
        else:
            logger.error(f"✗ 环境配置检查失败，发现 {len(self.errors)} 个错误")
        
        # 添加汇总信息
        results["summary"] = {
            "passed": passed,
            "errors": self.errors.copy(),
            "warnings": self.warnings.copy(),
            "info": self.info.copy(),
        }
        
        return passed, results
    
    def _check_python_version(self) -> Tuple[bool, Dict]:
        """
        检查Python版本
        
        返回:
            (是否通过, 版本信息)
        """
        current_version = sys.version_info[:2]
        required = self.REQUIRED_PYTHON_VERSION
        
        info = {
            "current": f"{current_version[0]}.{current_version[1]}",
            "required": f"{required[0]}.{required[1]}",
            "full_version": sys.version,
        }
        
        if current_version >= required:
            self.info.append(f"Python版本: {info['current']} (满足要求 >= {info['required']})")
            return True, info
        else:
            return False, info
    
    def _check_env_file(self) -> Tuple[bool, str]:
        """
        检查环境文件是否存在
        
        返回:
            (是否通过, 文件状态信息)
        """
        if os.path.exists(self.env_file):
            self.info.append(f"环境文件存在: {self.env_file}")
            return True, f"存在 ({self.env_file})"
        else:
            return False, f"不存在 ({self.env_file})"
    
    def _check_package(self, package_name: str, description: str) -> Tuple[bool, Dict]:
        """
        检查Python包是否已安装
        
        参数:
            package_name: 包名（注意：有些包的导入名和安装名不同）
            description: 包的描述
        
        返回:
            (是否安装, 包信息)
        """
        # 处理包名映射（安装名 -> 导入名）
        import_name_mapping = {
            "python-dotenv": "dotenv",
        }
        
        import_name = import_name_mapping.get(package_name, package_name)
        
        try:
            # 尝试导入包
            module = __import__(import_name)
            
            # 获取版本信息
            version = getattr(module, "__version__", "unknown")
            
            info = {
                "installed": True,
                "version": version,
                "description": description,
                "import_name": import_name,
                "package_name": package_name,
            }
            
            return True, info
            
        except ImportError:
            info = {
                "installed": False,
                "version": None,
                "description": description,
                "import_name": import_name,
                "package_name": package_name,
                "install_command": f"pip install {package_name}",
            }
            
            return False, info
    
    def _check_env_variable(
        self, 
        var_name: str, 
        var_config: Dict
    ) -> Tuple[bool, str]:
        """
        检查环境变量
        
        参数:
            var_name: 环境变量名
            var_config: 变量配置
        
        返回:
            (是否有效, 状态信息)
        """
        value = os.getenv(var_name)
        
        # 检查是否存在
        if value is None:
            return False, f"环境变量 {var_name} 未设置"
        
        # 清理值（移除引号和空格）
        cleaned_value = value.strip().strip('"').strip("'")
        
        # 检查是否为空
        if not cleaned_value:
            return False, f"环境变量 {var_name} 为空"
        
        # 应用验证器
        validators = var_config.get("validators", [])
        for validator in validators:
            if not validator(cleaned_value):
                return False, f"环境变量 {var_name} 验证失败（可能是示例值）"
        
        # 检查是否为占位符
        placeholder_patterns = [
            "your_",
            "请输入",
            "xxx",
            "***",
            "placeholder",
        ]
        
        for pattern in placeholder_patterns:
            if pattern.lower() in cleaned_value.lower():
                return False, f"环境变量 {var_name} 看起来是占位符，请替换为真实值"
        
        # 所有检查通过
        # 隐藏敏感信息（只显示前4位和后4位）
        if len(cleaned_value) > 8:
            masked_value = cleaned_value[:4] + "..." + cleaned_value[-4:]
        else:
            masked_value = "****"
        
        self.info.append(f"环境变量 {var_name}: 已配置 ({masked_value})")
        
        return True, f"已配置 ({masked_value})"
    
    def generate_report(self, results: Dict) -> str:
        """
        生成环境检查报告
        
        参数:
            results: 检查结果
        
        返回:
            格式化的报告字符串
        """
        lines = []
        
        # 标题
        lines.append("=" * 70)
        lines.append("环境配置检查报告".center(70))
        lines.append("=" * 70)
        lines.append("")
        
        # 汇总状态
        summary = results.get("summary", {})
        passed = summary.get("passed", False)
        
        if passed:
            lines.append("状态: ✓ 所有检查通过")
        else:
            lines.append("状态: ✗ 发现问题")
        
        lines.append("")
        
        # Python版本
        python_info = results.get("python_version", {})
        lines.append(f"Python版本:")
        lines.append(f"  当前: {python_info.get('current', 'unknown')}")
        lines.append(f"  要求: >= {python_info.get('required', 'unknown')}")
        lines.append("")
        
        # 必需依赖
        lines.append("必需依赖:")
        for pkg, info in results.get("required_packages", {}).items():
            if info.get("installed"):
                status = "✓ 已安装"
                version = info.get("version", "unknown")
                lines.append(f"  {pkg}: {status} (v{version})")
            else:
                status = "✗ 未安装"
                install_cmd = info.get("install_command", f"pip install {pkg}")
                lines.append(f"  {pkg}: {status}")
                lines.append(f"    安装命令: {install_cmd}")
        lines.append("")
        
        # 推荐依赖
        lines.append("推荐依赖:")
        for pkg, info in results.get("recommended_packages", {}).items():
            if info.get("installed"):
                status = "✓ 已安装"
                version = info.get("version", "unknown")
                lines.append(f"  {pkg}: {status} (v{version})")
            else:
                status = "⚠ 未安装（推荐）"
                install_cmd = info.get("install_command", f"pip install {pkg}")
                lines.append(f"  {pkg}: {status}")
                lines.append(f"    安装命令: {install_cmd}")
        lines.append("")
        
        # 环境变量
        lines.append("环境变量:")
        for var, info in results.get("env_variables", {}).items():
            var_config = self.REQUIRED_ENV_VARS.get(var, {})
            required = var_config.get("required", True)
            
            # 检查状态
            is_valid = "已配置" in str(info)
            
            if is_valid:
                status = "✓ 已配置"
            elif required:
                status = "✗ 未配置（必需）"
            else:
                status = "⚠ 未配置（可选）"
            
            lines.append(f"  {var}: {status}")
            lines.append(f"    描述: {var_config.get('description', 'N/A')}")
        lines.append("")
        
        # 错误和警告
        if self.errors:
            lines.append("错误:")
            for error in self.errors:
                lines.append(f"  ✗ {error}")
            lines.append("")
        
        if self.warnings:
            lines.append("警告:")
            for warning in self.warnings:
                lines.append(f"  ⚠ {warning}")
            lines.append("")
        
        # 信息
        if self.info:
            lines.append("信息:")
            for info_msg in self.info:
                lines.append(f"  ℹ {info_msg}")
            lines.append("")
        
        # 底部
        lines.append("=" * 70)
        
        return "\n".join(lines)
    
    def fix_common_issues(self, results: Dict) -> List[str]:
        """
        尝试修复常见问题
        
        参数:
            results: 检查结果
        
        返回:
            已修复的问题列表
        """
        fixed = []
        
        # 1. 创建.env文件（如果不存在）
        env_file_status = results.get("env_file_status", "")
        if "不存在" in env_file_status:
            try:
                # 创建示例.env文件
                example_content = """# API密钥配置
# 请将以下示例值替换为你的真实API密钥

# 通义千问API密钥
# 申请地址: https://dashscope.console.aliyun.com/
QWEN_API_KEY=your_qwen_api_key_here

# DeepSeek API密钥
# 申请地址: https://platform.deepseek.com/
DEEPSEEK_API_KEY=your_deepseek_api_key_here
"""
                with open(self.env_file, 'w', encoding='utf-8') as f:
                    f.write(example_content)
                
                fixed.append(f"已创建示例环境文件: {self.env_file}")
                logger.info(f"✓ 已创建示例环境文件: {self.env_file}")
                
            except Exception as e:
                logger.error(f"创建环境文件失败: {e}")
        
        return fixed


def run_environment_check(env_file: str = ".env", auto_fix: bool = True) -> Tuple[bool, Dict]:
    """
    便捷函数：运行环境检查
    
    参数:
        env_file: 环境变量文件路径
        auto_fix: 是否自动修复常见问题
    
    返回:
        (是否通过检查, 检查结果)
    """
    checker = EnvironmentChecker(env_file)
    passed, results = checker.check_all()
    
    # 自动修复
    if auto_fix and not passed:
        fixed = checker.fix_common_issues(results)
        if fixed:
            results["auto_fixed"] = fixed
    
    # 生成并打印报告
    report = checker.generate_report(results)
    print(report)
    
    return passed, results


if __name__ == "__main__":
    # 作为独立脚本运行时执行环境检查
    print("\n正在检查环境配置...\n")
    run_environment_check(auto_fix=True)
