#!/usr/bin/env python3
"""
音频处理基础验证脚本

此脚本用于验证音频缓冲区和分段器的基本功能：
1. 创建模拟音频数据
2. 测试缓冲区的读写功能
3. 测试分段器的分段逻辑
4. 验证分段时长在 1.5-3.0 秒范围内
5. 验证重叠窗口的正确性

验收标准:
- 分段时长在 1.5-3.0 秒范围内
- 重叠窗口正确
"""

import numpy as np
import sys
import os
from typing import List

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.audio.buffer import AudioBuffer
from src.audio.segmenter import AudioSegmenter
from src.models import AudioSegment


def generate_test_audio(duration_seconds: float, sample_rate: int = 16000, frequency: float = 440.0) -> np.ndarray:
    """
    生成测试用的正弦波音频数据
    
    Args:
        duration_seconds: 音频时长（秒）
        sample_rate: 采样率
        frequency: 频率（Hz）
    
    Returns:
        音频数据数组
    """
    num_samples = int(duration_seconds * sample_rate)
    t = np.linspace(0, duration_seconds, num_samples, False)
    # 生成正弦波，幅度为 0.5 以避免削波
    audio = 0.5 * np.sin(2 * np.pi * frequency * t)
    return audio.astype(np.float32)


def test_audio_buffer():
    """测试音频缓冲区功能"""
    print("🔍 测试音频缓冲区...")
    
    # 创建缓冲区
    buffer = AudioBuffer(max_duration_seconds=10.0, sample_rate=16000)
    
    # 生成测试数据
    test_data = generate_test_audio(2.0, 16000)  # 2秒音频
    print(f"  生成测试音频: {len(test_data)} 样本 ({len(test_data)/16000:.2f} 秒)")
    
    # 测试写入
    buffer.write(test_data)
    available = buffer.available_samples()
    print(f"  写入后可用样本: {available} ({available/16000:.2f} 秒)")
    
    # 测试读取
    read_samples = 16000  # 1秒
    read_data = buffer.read(read_samples)
    
    if read_data is not None:
        print(f"  读取样本: {len(read_data)} ({len(read_data)/16000:.2f} 秒)")
        remaining = buffer.available_samples()
        print(f"  读取后剩余: {remaining} ({remaining/16000:.2f} 秒)")
        
        # 验证数据完整性
        original_segment = test_data[:read_samples]
        if np.allclose(read_data, original_segment, rtol=1e-5):
            print("  ✅ 数据完整性验证通过")
        else:
            print("  ❌ 数据完整性验证失败")
            return False
    else:
        print("  ❌ 读取数据失败")
        return False
    
    # 测试预览功能
    peek_data = buffer.peek(8000)  # 0.5秒
    if peek_data is not None:
        print(f"  预览样本: {len(peek_data)} ({len(peek_data)/16000:.2f} 秒)")
        # 预览后可用样本数不应改变
        if buffer.available_samples() == remaining:
            print("  ✅ 预览功能验证通过")
        else:
            print("  ❌ 预览功能验证失败")
            return False
    
    print("  ✅ 音频缓冲区测试通过\n")
    return True


def test_audio_segmenter():
    """测试音频分段器功能"""
    print("🔍 测试音频分段器...")
    
    # 测试不同的分段配置
    test_configs = [
        {"segment_duration": 1.5, "overlap_duration": 0.2},
        {"segment_duration": 2.0, "overlap_duration": 0.5},
        {"segment_duration": 2.5, "overlap_duration": 0.3},
        {"segment_duration": 3.0, "overlap_duration": 0.8},
    ]
    
    for i, config in enumerate(test_configs):
        print(f"  配置 {i+1}: 段时长={config['segment_duration']}s, 重叠={config['overlap_duration']}s")
        
        # 创建分段器
        try:
            segmenter = AudioSegmenter(
                segment_duration=config['segment_duration'],
                overlap_duration=config['overlap_duration'],
                sample_rate=16000
            )
        except ValueError as e:
            print(f"    ❌ 分段器创建失败: {e}")
            return False
        
        # 创建缓冲区并填充测试数据
        buffer = AudioBuffer(max_duration_seconds=20.0, sample_rate=16000)
        
        # 生成较长的测试音频（10秒）
        test_audio = generate_test_audio(10.0, 16000, frequency=440.0 + i * 100)
        buffer.write(test_audio)
        
        # 处理分段
        segments: List[AudioSegment] = []
        for segment in segmenter.process(buffer):
            segments.append(segment)
            # 限制处理的段数以避免无限循环
            if len(segments) >= 10:
                break
        
        print(f"    生成段数: {len(segments)}")
        
        if len(segments) == 0:
            print("    ❌ 未生成任何音频段")
            return False
        
        # 验证每个段的时长
        all_durations_valid = True
        for j, segment in enumerate(segments):
            duration = segment.end_time - segment.start_time
            data_duration = len(segment.data) / 16000
            
            print(f"    段 {j+1}: 时间戳时长={duration:.3f}s, 数据时长={data_duration:.3f}s")
            
            # 验证时长在有效范围内（允许小的误差）
            if not (1.4 <= duration <= 3.1):  # 允许0.1秒误差
                print(f"      ❌ 段时长 {duration:.3f}s 超出范围 [1.5, 3.0]")
                all_durations_valid = False
            
            # 验证数据长度与时间戳一致
            if abs(duration - data_duration) > 0.1:  # 允许0.1秒误差
                print(f"      ❌ 时间戳与数据长度不一致")
                all_durations_valid = False
        
        if not all_durations_valid:
            return False
        
        # 验证重叠窗口
        if len(segments) >= 2:
            overlap_valid = True
            expected_overlap = config['overlap_duration']
            
            for j in range(len(segments) - 1):
                current_end = segments[j].end_time
                next_start = segments[j + 1].start_time
                
                # 计算实际的步进时间
                step_time = next_start - segments[j].start_time
                expected_step = config['segment_duration'] - expected_overlap
                
                print(f"    段 {j+1}-{j+2}: 步进时间={step_time:.3f}s, 期望={expected_step:.3f}s")
                
                # 验证步进时间（允许小的误差）
                if abs(step_time - expected_step) > 0.1:
                    print(f"      ❌ 步进时间不正确")
                    overlap_valid = False
            
            if not overlap_valid:
                return False
        
        print(f"    ✅ 配置 {i+1} 验证通过")
    
    print("  ✅ 音频分段器测试通过\n")
    return True


def test_parameter_validation():
    """测试参数验证功能"""
    print("🔍 测试参数验证...")
    
    # 测试无效的段时长
    invalid_durations = [1.0, 1.4, 3.1, 5.0]
    for duration in invalid_durations:
        try:
            AudioSegmenter(segment_duration=duration, overlap_duration=0.5)
            print(f"  ❌ 应该拒绝段时长 {duration}s")
            return False
        except ValueError:
            print(f"  ✅ 正确拒绝段时长 {duration}s")
    
    # 测试无效的重叠时长
    invalid_overlaps = [-0.1, 2.5]  # 负值和大于段时长的值
    for overlap in invalid_overlaps:
        try:
            AudioSegmenter(segment_duration=2.0, overlap_duration=overlap)
            print(f"  ❌ 应该拒绝重叠时长 {overlap}s")
            return False
        except ValueError:
            print(f"  ✅ 正确拒绝重叠时长 {overlap}s")
    
    print("  ✅ 参数验证测试通过\n")
    return True


def main():
    """主函数"""
    print("=" * 60)
    print("🔍 音频处理基础验证脚本")
    print("=" * 60)
    print()
    
    # 运行所有测试
    tests = [
        ("音频缓冲区", test_audio_buffer),
        ("音频分段器", test_audio_segmenter),
        ("参数验证", test_parameter_validation),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} 测试失败")
        except Exception as e:
            print(f"❌ {test_name} 测试出现异常: {e}")
            import traceback
            traceback.print_exc()
    
    print("=" * 60)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！")
        print()
        print("验收标准检查:")
        print("✅ 分段时长在 1.5-3.0 秒范围内")
        print("✅ 重叠窗口正确")
        print("✅ 缓冲区数据完整性")
        print("✅ 参数验证正确")
        return True
    else:
        print("❌ 部分测试失败，请检查实现")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)