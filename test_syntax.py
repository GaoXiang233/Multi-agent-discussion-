"""
语法检查测试脚本
检查所有Python文件的语法正确性
"""

import os
import sys
import py_compile
import traceback


def check_file_syntax(file_path):
    """检查单个文件的语法"""
    try:
        py_compile.compile(file_path, doraise=True)
        return True, None
    except py_compile.PyCompileError as e:
        return False, str(e)
    except Exception as e:
        return False, str(e)


def main():
    """主函数"""
    print("=" * 70)
    print("语法检查测试".center(70))
    print("=" * 70)
    print()
    
    # 要检查的文件列表
    files_to_check = [
        "models.py",
        "api_client.py",
        "discussion_logic.py",
        "judge_evaluator.py",
        "proposal_storage.py",
        "output_formatter.py",
        "environment_checker.py",
        "main.py",
    ]
    
    results = []
    all_passed = True
    
    for file_name in files_to_check:
        if os.path.exists(file_name):
            print(f"检查: {file_name}...", end=" ")
            passed, error = check_file_syntax(file_name)
            
            if passed:
                print("[OK] 通过")
                results.append((file_name, True, None))
            else:
                print("[FAIL] 失败")
                print(f"  错误: {error}")
                results.append((file_name, False, error))
                all_passed = False
        else:
            print(f"检查: {file_name}... [FAIL] 文件不存在")
            results.append((file_name, False, "文件不存在"))
            all_passed = False
    
    print()
    print("=" * 70)
    
    if all_passed:
        print("[OK] 所有文件语法检查通过！".center(70))
    else:
        print("[FAIL] 部分文件语法检查失败".center(70))
        print()
        print("失败的文件:")
        for file_name, passed, error in results:
            if not passed:
                print(f"  - {file_name}: {error}")
    
    print("=" * 70)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
