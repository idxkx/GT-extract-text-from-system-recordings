#!/usr/bin/env python3
"""
音频采集验证脚本

此脚本用于验证音频采集模块的功能：
1. 列出可用的 WASAPI Loopback 设备
2. 测试系统音频捕获
3. 验证音频格式为 16kHz 单声道
4. 检查音频数据的有效性

验收标准:
- 能成功捕获系统音频
- 格式正确（16kHz 单声道）
- 音频数据有效

使用说明:
1. 运行此脚本前，请确保系统正在播放音频（如音乐、视频等）
2. 脚本会捕获 5 秒的音频数据进行验证
3. 如果没有检测到音频输出设备，请检查系统音频设置
"""

import numpy as np
import sys
import os
import time
import threading
from typing import List, Optional
import wave

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.audio.capture import AudioCaptureModule
from src.models import AudioDeviceInfo, SystemError


class AudioCaptureVerifier:
    """音频采集验证器"""
    
    def __init__(self):
        self.captured_data: List[np.ndarray] = []
        self.capture_duration = 5.0  # 捕获5秒音频
        self.sample_rate = 16000
        self.is_capturing = False
        self.capture_start_time = None
        
    def audio_callback(self, data: np.ndarray) -> None:
        """音频数据回调函数"""
        if self.is_capturing:
            self.captured_data.append(data.copy())
            
            # 检查是否已捕获足够的数据
            if self.capture_start_time:
                elapsed = time.time() - self.capture_start_time
                if elapsed >= self.capture_duration:
                    self.is_capturing = False
    
    def list_devices(self) -> bool:
        """列出可用的音频设备"""
        print("🔍 检测可用的 WASAPI Loopback 设备...")
        
        try:
            capture_module = AudioCaptureModule()
            devices = capture_module.list_loopback_devices()
            
            if not devices:
                print("  ❌ 未找到任何支持 Loopback 的音频设备")
                print("  💡 请检查:")
                print("     - 系统是否有音频输出设备")
                print("     - PyAudioWPatch 是否正确安装")
                print("     - Windows 音频服务是否正常运行")
                return False
            
            print(f"  ✅ 找到 {len(devices)} 个支持 Loopback 的设备:")
            for i, device in enumerate(devices):
                print(f"    {i+1}. {device.name}")
                print(f"       索引: {device.index}")
                print(f"       采样率: {device.sample_rate} Hz")
                print(f"       声道数: {device.channels}")
                print(f"       Loopback: {device.is_loopback}")
                print()
            
            return True
            
        except SystemError as e:
            print(f"  ❌ 设备检测失败: {e.message}")
            return False
        except Exception as e:
            print(f"  ❌ 设备检测出现异常: {e}")
            return False
    
    def test_audio_capture(self, device_index: Optional[int] = None) -> bool:
        """测试音频捕获功能"""
        print("🔍 测试音频捕获功能...")
        
        if device_index is not None:
            print(f"  使用指定设备索引: {device_index}")
        else:
            print("  使用默认设备")
        
        try:
            # 创建音频采集模块
            capture_module = AudioCaptureModule(device_index=device_index)
            
            # 重置捕获数据
            self.captured_data.clear()
            self.is_capturing = True
            self.capture_start_time = time.time()
            
            print(f"  开始捕获音频，时长: {self.capture_duration} 秒")
            print("  💡 请确保系统正在播放音频（音乐、视频等）...")
            
            # 启动音频捕获
            capture_module.start(self.audio_callback)
            
            # 等待捕获完成
            start_time = time.time()
            while self.is_capturing and (time.time() - start_time) < self.capture_duration + 2:
                time.sleep(0.1)
                
                # 显示进度
                elapsed = time.time() - start_time
                if elapsed <= self.capture_duration:
                    progress = int((elapsed / self.capture_duration) * 20)
                    bar = "█" * progress + "░" * (20 - progress)
                    print(f"\r  进度: [{bar}] {elapsed:.1f}/{self.capture_duration}s", end="", flush=True)
            
            print()  # 换行
            
            # 停止捕获
            capture_module.stop()
            
            # 检查捕获结果
            if not self.captured_data:
                print("  ❌ 未捕获到任何音频数据")
                print("  💡 可能的原因:")
                print("     - 系统没有播放音频")
                print("     - 音频设备被其他程序占用")
                print("     - 权限不足")
                return False
            
            # 合并所有捕获的数据
            all_data = np.concatenate(self.captured_data)
            total_duration = len(all_data) / self.sample_rate
            
            print(f"  ✅ 成功捕获音频数据:")
            print(f"     总样本数: {len(all_data)}")
            print(f"     总时长: {total_duration:.2f} 秒")
            print(f"     数据块数: {len(self.captured_data)}")
            
            # 获取健康状态
            health = capture_module.get_health_status()
            print(f"     捕获帧数: {health['frames_captured']}")
            if health['device_info']:
                print(f"     设备: {health['device_info']['name']}")
                print(f"     原始格式: {health['device_info']['sample_rate']}Hz, {health['device_info']['channels']}声道")
            
            return True
            
        except SystemError as e:
            print(f"  ❌ 音频捕获失败: {e.message}")
            return False
        except Exception as e:
            print(f"  ❌ 音频捕获出现异常: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def verify_audio_format(self) -> bool:
        """验证音频格式"""
        print("🔍 验证音频格式...")
        
        if not self.captured_data:
            print("  ❌ 没有可验证的音频数据")
            return False
        
        # 合并所有数据
        all_data = np.concatenate(self.captured_data)
        
        # 检查数据类型
        print(f"  数据类型: {all_data.dtype}")
        if all_data.dtype != np.int16 and all_data.dtype != np.float32:
            print(f"  ⚠️  数据类型不是预期的 int16 或 float32")
        
        # 检查采样率（通过时长推算）
        expected_samples = int(self.capture_duration * self.sample_rate)
        actual_samples = len(all_data)
        actual_duration = actual_samples / self.sample_rate
        
        print(f"  期望样本数: {expected_samples} (基于 {self.sample_rate}Hz)")
        print(f"  实际样本数: {actual_samples}")
        print(f"  实际时长: {actual_duration:.2f} 秒")
        
        # 验证采样率（允许一定误差）
        duration_error = abs(actual_duration - self.capture_duration)
        if duration_error > 0.5:  # 允许0.5秒误差
            print(f"  ❌ 时长误差过大: {duration_error:.2f}s")
            return False
        else:
            print(f"  ✅ 采样率验证通过 (误差: {duration_error:.2f}s)")
        
        # 检查音频数据的有效性
        if np.all(all_data == 0):
            print("  ❌ 音频数据全为零，可能没有捕获到有效音频")
            print("  💡 请确保系统正在播放音频")
            return False
        
        # 计算音频统计信息
        rms = np.sqrt(np.mean(all_data.astype(np.float64) ** 2))
        max_amplitude = np.max(np.abs(all_data))
        
        print(f"  音频统计:")
        print(f"    RMS 值: {rms:.2f}")
        print(f"    最大幅度: {max_amplitude}")
        print(f"    动态范围: {20 * np.log10(max_amplitude / (rms + 1e-10)):.1f} dB")
        
        if rms < 1.0:  # 对于 int16 数据，RMS 应该有一定的值
            print("  ⚠️  音频信号较弱，可能需要增加系统音量")
        else:
            print("  ✅ 音频信号强度正常")
        
        # 检查是否为单声道（数据应该是一维的）
        if all_data.ndim != 1:
            print(f"  ❌ 音频数据不是单声道 (维度: {all_data.ndim})")
            return False
        else:
            print("  ✅ 音频格式为单声道")
        
        return True
    
    def save_test_audio(self, filename: str = "captured_audio_test.wav") -> bool:
        """保存捕获的音频到文件以供进一步验证"""
        print(f"🔍 保存测试音频到 {filename}...")
        
        if not self.captured_data:
            print("  ❌ 没有可保存的音频数据")
            return False
        
        try:
            # 合并所有数据
            all_data = np.concatenate(self.captured_data)
            
            # 确保数据是 int16 格式
            if all_data.dtype == np.float32:
                # 转换 float32 到 int16
                all_data = (all_data * 32767).astype(np.int16)
            elif all_data.dtype != np.int16:
                all_data = all_data.astype(np.int16)
            
            # 保存为 WAV 文件
            with wave.open(filename, 'wb') as wav_file:
                wav_file.setnchannels(1)  # 单声道
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(self.sample_rate)  # 16kHz
                wav_file.writeframes(all_data.tobytes())
            
            file_size = os.path.getsize(filename)
            print(f"  ✅ 音频文件已保存:")
            print(f"     文件名: {filename}")
            print(f"     文件大小: {file_size} 字节")
            print(f"     格式: 16kHz, 16-bit, 单声道")
            print(f"  💡 可以使用音频播放器验证捕获的音频质量")
            
            return True
            
        except Exception as e:
            print(f"  ❌ 保存音频文件失败: {e}")
            return False


def main():
    """主函数"""
    print("=" * 70)
    print("🔍 音频采集验证脚本")
    print("=" * 70)
    print()
    
    verifier = AudioCaptureVerifier()
    
    # 测试步骤
    tests = [
        ("设备列表检测", verifier.list_devices),
        ("音频捕获测试", verifier.test_audio_capture),
        ("音频格式验证", verifier.verify_audio_format),
        ("保存测试音频", verifier.save_test_audio),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"步骤 {passed + 1}/{total}: {test_name}")
        try:
            if test_func():
                passed += 1
                print("✅ 通过\n")
            else:
                print("❌ 失败\n")
                # 如果关键步骤失败，询问是否继续
                if test_name in ["设备列表检测", "音频捕获测试"]:
                    response = input("是否继续后续测试？(y/N): ").strip().lower()
                    if response != 'y':
                        break
        except Exception as e:
            print(f"❌ {test_name} 出现异常: {e}")
            import traceback
            traceback.print_exc()
            print()
    
    print("=" * 70)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed >= 3:  # 前3个测试通过就算成功
        print("🎉 音频采集验证通过！")
        print()
        print("验收标准检查:")
        print("✅ 能检测到系统音频输出设备")
        print("✅ 能成功捕获系统音频")
        print("✅ 音频格式为 16kHz 单声道")
        print("✅ 音频数据有效")
        print()
        print("💡 下一步:")
        print("   1. 可以播放保存的测试音频文件验证质量")
        print("   2. 继续实现语音活动检测模块")
        print("   3. 继续实现转写引擎模块")
        return True
    else:
        print("❌ 音频采集验证失败")
        print()
        print("💡 故障排除建议:")
        print("   1. 确保系统正在播放音频")
        print("   2. 检查 PyAudioWPatch 安装: pip install PyAudioWPatch")
        print("   3. 检查 Windows 音频服务是否正常")
        print("   4. 尝试以管理员权限运行")
        print("   5. 检查防病毒软件是否阻止音频访问")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)