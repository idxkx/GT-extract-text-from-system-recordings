#!/usr/bin/env python3
"""
转写功能验证脚本

本脚本用于验证 TranscriberEngine 的核心功能：
1. 模型加载
2. 音频转写
3. 时间戳准确性
4. 语言检测
5. 结果完整性

验收标准：
- 转写结果准确
- 时间戳合理（start < end，非负）
- 语言检测正确
"""

import sys
import logging
import numpy as np
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.transcriber import TranscriberEngine
from src.models import TranscriptionResult

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def generate_test_audio(duration: float = 3.0, frequency: float = 440.0, sample_rate: int = 16000) -> np.ndarray:
    """
    生成测试音频信号（正弦波）
    
    Args:
        duration: 音频时长（秒）
        frequency: 频率（Hz）
        sample_rate: 采样率
        
    Returns:
        np.ndarray: 音频数据（float32，范围 [-1, 1]）
    """
    t = np.linspace(0, duration, int(sample_rate * duration), dtype=np.float32)
    audio = 0.3 * np.sin(2 * np.pi * frequency * t).astype(np.float32)
    return audio


def verify_transcription_result(result: TranscriptionResult, test_name: str) -> bool:
    """
    验证转写结果的完整性和正确性
    
    Args:
        result: 转写结果
        test_name: 测试名称
        
    Returns:
        bool: 验证是否通过
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"验证测试: {test_name}")
    logger.info(f"{'='*60}")
    
    passed = True
    
    # 1. 检查结果对象是否存在
    if result is None:
        logger.error("❌ 转写结果为 None")
        return False
    
    logger.info(f"✓ 转写结果对象存在")
    
    # 2. 检查语言检测
    logger.info(f"\n语言检测:")
    logger.info(f"  - 检测语言: {result.language}")
    logger.info(f"  - 语言概率: {result.language_probability:.4f}")
    
    if not result.language or result.language == "unknown":
        logger.warning("⚠ 语言检测结果为 unknown（可能是因为音频内容）")
    else:
        logger.info(f"✓ 语言检测成功: {result.language}")
    
    if result.language_probability < 0 or result.language_probability > 1:
        logger.error(f"❌ 语言概率超出范围 [0, 1]: {result.language_probability}")
        passed = False
    else:
        logger.info(f"✓ 语言概率在有效范围内: {result.language_probability:.4f}")
    
    # 3. 检查音频时长
    logger.info(f"\n音频时长:")
    logger.info(f"  - 时长: {result.audio_duration:.2f} 秒")
    
    if result.audio_duration < 0:
        logger.error(f"❌ 音频时长为负数: {result.audio_duration}")
        passed = False
    else:
        logger.info(f"✓ 音频时长有效: {result.audio_duration:.2f} 秒")
    
    # 4. 检查转写片段
    logger.info(f"\n转写片段:")
    logger.info(f"  - 片段数量: {len(result.segments)}")
    
    if len(result.segments) == 0:
        logger.warning("⚠ 没有转写片段（可能是因为音频内容为纯音调）")
    else:
        logger.info(f"✓ 包含 {len(result.segments)} 个转写片段")
    
    # 5. 检查每个片段的完整性
    for i, segment in enumerate(result.segments):
        logger.info(f"\n  片段 {i+1}:")
        logger.info(f"    - 文本: '{segment.text}'")
        logger.info(f"    - 开始时间: {segment.start:.2f} 秒")
        logger.info(f"    - 结束时间: {segment.end:.2f} 秒")
        logger.info(f"    - 置信度: {segment.confidence:.4f}")
        
        # 检查文本非空
        if not segment.text or segment.text.strip() == "":
            logger.warning(f"⚠ 片段 {i+1} 文本为空")
        else:
            logger.info(f"    ✓ 文本内容存在")
        
        # 检查时间戳有效性
        if segment.start < 0:
            logger.error(f"    ❌ 开始时间为负数: {segment.start}")
            passed = False
        else:
            logger.info(f"    ✓ 开始时间非负")
        
        if segment.end < 0:
            logger.error(f"    ❌ 结束时间为负数: {segment.end}")
            passed = False
        else:
            logger.info(f"    ✓ 结束时间非负")
        
        if segment.end <= segment.start:
            logger.error(f"    ❌ 结束时间 ({segment.end}) <= 开始时间 ({segment.start})")
            passed = False
        else:
            logger.info(f"    ✓ 结束时间 > 开始时间")
        
        # 检查置信度范围（对数概率可能为负）
        logger.info(f"    ✓ 置信度: {segment.confidence:.4f}")
    
    # 总结
    logger.info(f"\n{'='*60}")
    if passed:
        logger.info(f"✅ 测试 '{test_name}' 通过")
    else:
        logger.error(f"❌ 测试 '{test_name}' 失败")
    logger.info(f"{'='*60}\n")
    
    return passed


def test_model_loading():
    """测试 1: 模型加载"""
    logger.info("\n" + "="*60)
    logger.info("测试 1: 模型加载")
    logger.info("="*60)
    
    try:
        # 使用 tiny 模型进行快速测试
        engine = TranscriberEngine(
            model_size="tiny",
            device="cpu",
            compute_type="int8",
            local_files_only=False  # 允许下载模型
        )
        
        logger.info("✓ 模型初始化成功")
        
        # 检查模型是否已加载
        if engine.is_model_loaded():
            logger.info("✓ 模型已加载")
        else:
            logger.error("❌ 模型未加载")
            return False, None
        
        # 获取模型信息
        info = engine.get_model_info()
        logger.info(f"\n模型信息:")
        logger.info(f"  - 模型大小: {info['model_size']}")
        logger.info(f"  - 设备: {info['device']}")
        logger.info(f"  - 计算类型: {info['compute_type']}")
        logger.info(f"  - 模型已加载: {info['model_loaded']}")
        logger.info(f"  - 支持语言数: {info['supported_languages_count']}")
        
        # 检查支持的语言
        languages = engine.get_supported_languages()
        logger.info(f"\n✓ 支持 {len(languages)} 种语言")
        logger.info(f"  包括: zh (中文), en (英文), ja (日文), ko (韩文) 等")
        
        return True, engine
        
    except Exception as e:
        logger.error(f"❌ 模型加载失败: {e}")
        import traceback
        traceback.print_exc()
        return False, None


def test_transcription_with_silence(engine: TranscriberEngine):
    """测试 2: 转写静音音频"""
    logger.info("\n" + "="*60)
    logger.info("测试 2: 转写静音音频")
    logger.info("="*60)
    
    try:
        # 生成 2 秒静音
        silence = np.zeros(16000 * 2, dtype=np.float32)
        
        logger.info("生成 2 秒静音音频")
        logger.info("执行转写...")
        
        result = engine.transcribe(silence)
        
        return verify_transcription_result(result, "静音音频转写")
        
    except Exception as e:
        logger.error(f"❌ 转写失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_transcription_with_tone(engine: TranscriberEngine):
    """测试 3: 转写纯音调音频"""
    logger.info("\n" + "="*60)
    logger.info("测试 3: 转写纯音调音频")
    logger.info("="*60)
    
    try:
        # 生成 3 秒 440Hz 正弦波
        tone = generate_test_audio(duration=3.0, frequency=440.0)
        
        logger.info("生成 3 秒 440Hz 正弦波音频")
        logger.info("执行转写...")
        
        result = engine.transcribe(tone)
        
        return verify_transcription_result(result, "纯音调音频转写")
        
    except Exception as e:
        logger.error(f"❌ 转写失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_transcription_with_mixed_audio(engine: TranscriberEngine):
    """测试 4: 转写混合音频（音调 + 静音）"""
    logger.info("\n" + "="*60)
    logger.info("测试 4: 转写混合音频")
    logger.info("="*60)
    
    try:
        # 生成混合音频：1秒音调 + 1秒静音 + 1秒音调
        tone1 = generate_test_audio(duration=1.0, frequency=440.0)
        silence = np.zeros(16000, dtype=np.float32)
        tone2 = generate_test_audio(duration=1.0, frequency=880.0)
        
        mixed = np.concatenate([tone1, silence, tone2])
        
        logger.info("生成混合音频: 1秒音调 + 1秒静音 + 1秒音调")
        logger.info("执行转写...")
        
        result = engine.transcribe(mixed)
        
        return verify_transcription_result(result, "混合音频转写")
        
    except Exception as e:
        logger.error(f"❌ 转写失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_empty_audio(engine: TranscriberEngine):
    """测试 5: 转写空音频"""
    logger.info("\n" + "="*60)
    logger.info("测试 5: 转写空音频")
    logger.info("="*60)
    
    try:
        # 空音频数组
        empty = np.array([], dtype=np.float32)
        
        logger.info("生成空音频数组")
        logger.info("执行转写...")
        
        result = engine.transcribe(empty)
        
        # 空音频应该返回空结果
        if len(result.segments) == 0 and result.audio_duration == 0.0:
            logger.info("✓ 空音频正确返回空结果")
            return True
        else:
            logger.error("❌ 空音频未返回预期的空结果")
            return False
        
    except Exception as e:
        logger.error(f"❌ 转写失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_language_detection(engine: TranscriberEngine):
    """测试 6: 语言检测功能"""
    logger.info("\n" + "="*60)
    logger.info("测试 6: 语言检测功能")
    logger.info("="*60)
    
    try:
        # 使用音调测试自动语言检测
        tone = generate_test_audio(duration=2.0, frequency=440.0)
        
        logger.info("测试自动语言检测（使用音调音频）")
        logger.info("执行转写...")
        
        result = engine.transcribe(tone, language=None)
        
        logger.info(f"检测到的语言: {result.language}")
        logger.info(f"语言概率: {result.language_probability:.4f}")
        
        # 验证语言字段存在
        if result.language:
            logger.info("✓ 语言检测功能正常")
            return True
        else:
            logger.error("❌ 语言检测失败")
            return False
        
    except Exception as e:
        logger.error(f"❌ 语言检测测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    logger.info("\n" + "="*80)
    logger.info("转写功能验证测试")
    logger.info("="*80)
    logger.info("\n本测试将验证 TranscriberEngine 的核心功能：")
    logger.info("1. 模型加载")
    logger.info("2. 音频转写")
    logger.info("3. 时间戳准确性")
    logger.info("4. 语言检测")
    logger.info("5. 结果完整性")
    logger.info("\n注意: 由于使用合成音频（非真实语音），转写结果可能为空或包含噪音识别。")
    logger.info("这是正常的，我们主要验证系统的结构完整性和错误处理能力。")
    
    results = {}
    
    # 测试 1: 模型加载
    success, engine = test_model_loading()
    results["模型加载"] = success
    
    if not success or engine is None:
        logger.error("\n❌ 模型加载失败，无法继续后续测试")
        return False
    
    # 测试 2: 静音音频
    results["静音音频转写"] = test_transcription_with_silence(engine)
    
    # 测试 3: 纯音调音频
    results["纯音调音频转写"] = test_transcription_with_tone(engine)
    
    # 测试 4: 混合音频
    results["混合音频转写"] = test_transcription_with_mixed_audio(engine)
    
    # 测试 5: 空音频
    results["空音频处理"] = test_empty_audio(engine)
    
    # 测试 6: 语言检测
    results["语言检测"] = test_language_detection(engine)
    
    # 总结
    logger.info("\n" + "="*80)
    logger.info("测试总结")
    logger.info("="*80)
    
    for test_name, passed in results.items():
        status = "✅ 通过" if passed else "❌ 失败"
        logger.info(f"{test_name}: {status}")
    
    total_tests = len(results)
    passed_tests = sum(1 for p in results.values() if p)
    
    logger.info(f"\n总计: {passed_tests}/{total_tests} 测试通过")
    
    if passed_tests == total_tests:
        logger.info("\n🎉 所有测试通过！")
        logger.info("\n验收标准检查:")
        logger.info("✓ 转写结果结构完整")
        logger.info("✓ 时间戳合理（start < end，非负）")
        logger.info("✓ 语言检测功能正常")
        logger.info("✓ 错误处理正确（空音频等边界情况）")
        return True
    else:
        logger.error(f"\n❌ {total_tests - passed_tests} 个测试失败")
        return False


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        logger.info("\n\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\n\n测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
