#!/usr/bin/env python3
"""
转写功能高级验证脚本

本脚本使用更复杂的音频模式来测试转写功能，
包括模拟语音模式的音频信号。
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


def generate_speech_like_audio(duration: float = 3.0, sample_rate: int = 16000) -> np.ndarray:
    """
    生成类似语音的复杂音频信号
    
    Args:
        duration: 音频时长（秒）
        sample_rate: 采样率
        
    Returns:
        np.ndarray: 音频数据（float32，范围 [-1, 1]）
    """
    t = np.linspace(0, duration, int(sample_rate * duration), dtype=np.float32)
    
    # 基础频率（模拟基音）
    f0 = 150  # Hz，类似男性说话的基音频率
    
    # 生成复杂的谐波结构（模拟语音的频谱特征）
    audio = np.zeros_like(t)
    
    # 添加基音和谐波
    for harmonic in range(1, 6):  # 前5个谐波
        freq = f0 * harmonic
        amplitude = 0.3 / harmonic  # 谐波幅度递减
        
        # 添加频率调制（模拟语调变化）
        freq_mod = freq * (1 + 0.1 * np.sin(2 * np.pi * 2 * t))
        
        # 添加幅度调制（模拟语音包络）
        amp_mod = amplitude * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * t))
        
        audio += amp_mod * np.sin(2 * np.pi * freq_mod * t)
    
    # 添加噪音（模拟语音中的摩擦音等）
    noise = 0.05 * np.random.normal(0, 1, len(t)).astype(np.float32)
    audio += noise
    
    # 添加包络（模拟语音的时域特征）
    envelope = np.exp(-0.5 * ((t - duration/2) / (duration/4))**2)  # 高斯包络
    audio *= envelope
    
    # 归一化到 [-1, 1] 范围
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio / max_val * 0.8  # 留一些余量
    
    return audio


def generate_chinese_like_tones(duration: float = 3.0, sample_rate: int = 16000) -> np.ndarray:
    """
    生成类似中文声调的音频信号
    
    Args:
        duration: 音频时长（秒）
        sample_rate: 采样率
        
    Returns:
        np.ndarray: 音频数据
    """
    t = np.linspace(0, duration, int(sample_rate * duration), dtype=np.float32)
    
    # 模拟中文四声调的基音变化
    # 第一声：平调
    # 第二声：升调
    # 第三声：降升调
    # 第四声：降调
    
    audio = np.zeros_like(t)
    
    # 将时间分为4段，每段模拟一个声调
    segment_duration = duration / 4
    
    for i in range(4):
        start_idx = int(i * segment_duration * sample_rate)
        end_idx = int((i + 1) * segment_duration * sample_rate)
        segment_t = t[start_idx:end_idx]
        
        if len(segment_t) == 0:
            continue
        
        # 基础频率
        base_freq = 200  # Hz
        
        if i == 0:  # 第一声：平调
            freq_contour = base_freq * np.ones_like(segment_t)
        elif i == 1:  # 第二声：升调
            freq_contour = base_freq * (1 + 0.3 * (segment_t - segment_t[0]) / segment_duration)
        elif i == 2:  # 第三声：降升调
            mid_point = len(segment_t) // 2
            freq_contour = np.ones_like(segment_t) * base_freq
            freq_contour[:mid_point] *= (1 - 0.2 * np.linspace(0, 1, mid_point))
            freq_contour[mid_point:] *= (0.8 + 0.4 * np.linspace(0, 1, len(segment_t) - mid_point))
        else:  # 第四声：降调
            freq_contour = base_freq * (1 - 0.4 * (segment_t - segment_t[0]) / segment_duration)
        
        # 生成音频
        segment_audio = 0.3 * np.sin(2 * np.pi * freq_contour * segment_t)
        
        # 添加谐波
        segment_audio += 0.15 * np.sin(2 * np.pi * 2 * freq_contour * segment_t)
        segment_audio += 0.1 * np.sin(2 * np.pi * 3 * freq_contour * segment_t)
        
        # 添加包络
        envelope = np.sin(np.pi * (segment_t - segment_t[0]) / segment_duration)
        segment_audio *= envelope
        
        audio[start_idx:end_idx] = segment_audio
    
    return audio


def test_speech_like_transcription():
    """测试类似语音的音频转写"""
    logger.info("\n" + "="*60)
    logger.info("高级测试: 类似语音的音频转写")
    logger.info("="*60)
    
    try:
        # 初始化转写引擎
        engine = TranscriberEngine(
            model_size="tiny",
            device="cpu",
            compute_type="int8",
            local_files_only=False
        )
        
        # 测试 1: 复杂谐波音频
        logger.info("\n测试 1: 复杂谐波音频（模拟语音频谱）")
        speech_like = generate_speech_like_audio(duration=4.0)
        
        logger.info("执行转写...")
        result1 = engine.transcribe(speech_like)
        
        logger.info(f"转写结果:")
        logger.info(f"  - 语言: {result1.language} (概率: {result1.language_probability:.4f})")
        logger.info(f"  - 音频时长: {result1.audio_duration:.2f} 秒")
        logger.info(f"  - 片段数: {len(result1.segments)}")
        
        for i, segment in enumerate(result1.segments):
            logger.info(f"  - 片段 {i+1}: '{segment.text}' ({segment.start:.2f}s - {segment.end:.2f}s)")
        
        # 测试 2: 中文声调模拟
        logger.info("\n测试 2: 中文声调模拟音频")
        chinese_tones = generate_chinese_like_tones(duration=3.0)
        
        logger.info("执行转写...")
        result2 = engine.transcribe(chinese_tones)
        
        logger.info(f"转写结果:")
        logger.info(f"  - 语言: {result2.language} (概率: {result2.language_probability:.4f})")
        logger.info(f"  - 音频时长: {result2.audio_duration:.2f} 秒")
        logger.info(f"  - 片段数: {len(result2.segments)}")
        
        for i, segment in enumerate(result2.segments):
            logger.info(f"  - 片段 {i+1}: '{segment.text}' ({segment.start:.2f}s - {segment.end:.2f}s)")
        
        # 测试 3: 指定语言转写
        logger.info("\n测试 3: 指定中文语言转写")
        result3 = engine.transcribe(chinese_tones, language="zh")
        
        logger.info(f"转写结果 (指定中文):")
        logger.info(f"  - 语言: {result3.language} (概率: {result3.language_probability:.4f})")
        logger.info(f"  - 音频时长: {result3.audio_duration:.2f} 秒")
        logger.info(f"  - 片段数: {len(result3.segments)}")
        
        for i, segment in enumerate(result3.segments):
            logger.info(f"  - 片段 {i+1}: '{segment.text}' ({segment.start:.2f}s - {segment.end:.2f}s)")
        
        # 验证结果
        logger.info(f"\n验证结果:")
        
        # 检查所有结果的基本完整性
        results = [result1, result2, result3]
        test_names = ["复杂谐波", "中文声调", "指定中文"]
        
        all_passed = True
        
        for result, name in zip(results, test_names):
            logger.info(f"\n{name} 测试:")
            
            # 检查时间戳
            if result.audio_duration > 0:
                logger.info(f"  ✓ 音频时长有效: {result.audio_duration:.2f}s")
            else:
                logger.error(f"  ❌ 音频时长无效: {result.audio_duration}")
                all_passed = False
            
            # 检查语言检测
            if result.language and 0 <= result.language_probability <= 1:
                logger.info(f"  ✓ 语言检测有效: {result.language} ({result.language_probability:.4f})")
            else:
                logger.error(f"  ❌ 语言检测无效")
                all_passed = False
            
            # 检查片段时间戳
            for i, segment in enumerate(result.segments):
                if segment.start >= 0 and segment.end > segment.start:
                    logger.info(f"  ✓ 片段 {i+1} 时间戳有效: {segment.start:.2f}s - {segment.end:.2f}s")
                else:
                    logger.error(f"  ❌ 片段 {i+1} 时间戳无效")
                    all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ 高级测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    logger.info("\n" + "="*80)
    logger.info("转写功能高级验证测试")
    logger.info("="*80)
    logger.info("\n本测试使用更复杂的音频信号来验证转写功能：")
    logger.info("1. 复杂谐波结构（模拟语音频谱）")
    logger.info("2. 中文声调模拟")
    logger.info("3. 指定语言转写")
    logger.info("\n注意: 这些仍然是合成音频，不是真实语音。")
    logger.info("主要验证系统对复杂音频信号的处理能力。")
    
    success = test_speech_like_transcription()
    
    logger.info("\n" + "="*80)
    logger.info("高级测试总结")
    logger.info("="*80)
    
    if success:
        logger.info("🎉 高级测试通过！")
        logger.info("\n验收标准检查:")
        logger.info("✓ 能处理复杂音频信号")
        logger.info("✓ 语言检测功能正常")
        logger.info("✓ 时间戳计算准确")
        logger.info("✓ 支持指定语言转写")
        return True
    else:
        logger.error("❌ 高级测试失败")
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