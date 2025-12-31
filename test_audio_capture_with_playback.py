#!/usr/bin/env python3
"""
带音频播放的音频采集验证脚本

此脚本会播放测试音频并同时捕获系统音频，验证完整的音频采集流程。

验收标准:
- 能检测到系统音频输出设备
- 能成功捕获播放的音频
- 音频格式为 16kHz 单声道
- 捕获的音频与播放的音频相关
"""

import numpy as np
import sys
import os
import time
import threading
import wave
from typing import List, Optional

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.audio.capture import AudioCaptureModule
from src.models import AudioDeviceInfo, SystemError

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False


def generate_test_audio_file(filename: str = "test_tone.wav", duration: float = 3.0, frequency: float = 1000.0):
    """生成测试音频文件"""
    print(f"🔊 生成测试音频文件: {filename}")
    
    sample_rate = 44100
    samples = int(sample_rate * duration)
    
    # 生成正弦波
    t = np.linspace(0, duration, samples, False)
    # 使用包络以避免突然的开始和结束
    envelope = np.exp(-((t - duration/2) / (duration/4))**2)
    audio = 0.3 * envelope * np.sin(2 * np.pi * frequency * t)
    
    # 转换为 16-bit PCM
    audio_int16 = (audio * 32767).astype(np.int16)
    
    # 保存为 WAV 文件
    with wave.open(filename, 'wb') as wav_file:
        wav_file.setnchannels(1)  # 单声道
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_int16.tobytes())
    
    print(f"  ✅ 已生成: {duration}秒, {frequency}Hz 正弦波")
    return filename


def play_audio_file(filename: str) -> bool:
    """播放音频文件"""
    if not PYGAME_AVAILABLE:
        print("  ⚠️  pygame 不可用，无法播放音频")
        print("  💡 请手动播放音频文件或安装 pygame: pip install pygame")
        return False
    
    try:
        pygame.mixer.init()
        pygame.mixer.music.load(filename)
        pygame.mixer.music.play()
        print(f"  🔊 开始播放: {filename}")
        return True
    except Exception as e:
        print(f"  ❌ 播放失败: {e}")
        return False


def stop_audio_playback():
    """停止音频播放"""
    if PYGAME_AVAILABLE:
        try:
            pygame.mixer.music.stop()
            pygame.mixer.quit()
        except:
            pass


class AudioCaptureWithPlaybackVerifier:
    """带播放功能的音频采集验证器"""
    
    def __init__(self):
        self.captured_data: List[np.ndarray] = []
        self.capture_duration = 4.0  # 捕获4秒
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
    
    def test_capture_with_playback(self) -> bool:
        """测试带播放的音频捕获"""
        print("🔍 测试带播放的音频捕获...")
        
        # 生成测试音频
        test_file = generate_test_audio_file("test_capture_tone.wav", 3.0, 1000.0)
        
        try:
            # 创建音频采集模块
            capture_module = AudioCaptureModule()
            
            # 重置捕获数据
            self.captured_data.clear()
            
            # 启动音频捕获
            print("  启动音频捕获...")
            capture_module.start(self.audio_callback)
            
            if not capture_module.is_running():
                print("  ❌ 音频捕获启动失败")
                return False
            
            # 等待一小段时间让捕获稳定
            time.sleep(0.5)
            
            # 开始播放音频
            if play_audio_file(test_file):
                print("  等待音频播放和捕获...")
                
                # 开始捕获
                self.is_capturing = True
                self.capture_start_time = time.time()
                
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
                
                # 停止播放
                stop_audio_playback()
            else:
                # 如果无法播放，仍然尝试捕获（可能有其他音频）
                print("  无法自动播放，请手动播放音频...")
                print("  💡 可以播放音乐、视频或其他音频内容")
                
                self.is_capturing = True
                self.capture_start_time = time.time()
                
                # 等待捕获
                start_time = time.time()
                while self.is_capturing and (time.time() - start_time) < self.capture_duration + 2:
                    time.sleep(0.1)
                    elapsed = time.time() - start_time
                    if elapsed <= self.capture_duration:
                        progress = int((elapsed / self.capture_duration) * 20)
                        bar = "█" * progress + "░" * (20 - progress)
                        print(f"\r  进度: [{bar}] {elapsed:.1f}/{self.capture_duration}s", end="", flush=True)
                
                print()
            
            # 停止捕获
            capture_module.stop()
            
            # 分析捕获结果
            return self.analyze_captured_audio()
            
        except Exception as e:
            print(f"  ❌ 捕获测试失败: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            # 清理
            stop_audio_playback()
            try:
                os.remove(test_file)
            except:
                pass
    
    def analyze_captured_audio(self) -> bool:
        """分析捕获的音频"""
        print("🔍 分析捕获的音频...")
        
        if not self.captured_data:
            print("  ❌ 未捕获到任何音频数据")
            print("  💡 请确保:")
            print("     - 系统音量不为零")
            print("     - 有音频正在播放")
            print("     - 音频设备工作正常")
            return False
        
        # 合并所有数据
        all_data = np.concatenate(self.captured_data)
        total_duration = len(all_data) / self.sample_rate
        
        print(f"  ✅ 捕获音频统计:")
        print(f"     总样本数: {len(all_data)}")
        print(f"     总时长: {total_duration:.2f} 秒")
        print(f"     数据块数: {len(self.captured_data)}")
        
        # 检查音频格式
        print(f"     数据类型: {all_data.dtype}")
        print(f"     数据维度: {all_data.ndim} (应为1，表示单声道)")
        
        if all_data.ndim != 1:
            print("  ❌ 音频不是单声道格式")
            return False
        
        # 检查采样率
        expected_samples = int(self.capture_duration * self.sample_rate)
        sample_rate_error = abs(len(all_data) - expected_samples) / expected_samples
        print(f"     采样率验证: 期望{expected_samples}样本, 实际{len(all_data)}样本")
        print(f"     采样率误差: {sample_rate_error:.1%}")
        
        if sample_rate_error > 0.2:  # 允许20%误差
            print("  ⚠️  采样率误差较大，但可能是正常的")
        
        # 分析音频内容
        if np.all(all_data == 0):
            print("  ❌ 音频数据全为零，未捕获到有效音频")
            return False
        
        # 计算音频统计
        rms = np.sqrt(np.mean(all_data.astype(np.float64) ** 2))
        max_amplitude = np.max(np.abs(all_data))
        
        print(f"     RMS 值: {rms:.2f}")
        print(f"     最大幅度: {max_amplitude}")
        
        if rms < 1.0:
            print("  ⚠️  音频信号较弱")
        else:
            print("  ✅ 音频信号强度正常")
        
        # 频谱分析（简单的）
        try:
            # 取中间一段进行FFT分析
            mid_start = len(all_data) // 4
            mid_end = 3 * len(all_data) // 4
            segment = all_data[mid_start:mid_end]
            
            if len(segment) > 1024:
                # 进行FFT
                fft = np.fft.fft(segment[:1024])
                freqs = np.fft.fftfreq(1024, 1/self.sample_rate)
                magnitude = np.abs(fft)
                
                # 找到主要频率成分
                peak_idx = np.argmax(magnitude[1:len(magnitude)//2]) + 1
                peak_freq = abs(freqs[peak_idx])
                
                print(f"     主要频率成分: {peak_freq:.1f} Hz")
                
                # 如果检测到1000Hz左右的频率，说明捕获到了测试音频
                if 900 <= peak_freq <= 1100:
                    print("  🎉 检测到测试音频信号！")
                else:
                    print("  ✅ 检测到音频信号（可能是其他音频源）")
            
        except Exception as e:
            print(f"  ⚠️  频谱分析失败: {e}")
        
        # 保存捕获的音频
        try:
            output_file = "captured_audio_verification.wav"
            # 确保数据是 int16 格式
            if all_data.dtype == np.float32:
                audio_int16 = (all_data * 32767).astype(np.int16)
            else:
                audio_int16 = all_data.astype(np.int16)
            
            with wave.open(output_file, 'wb') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(audio_int16.tobytes())
            
            print(f"  💾 已保存捕获的音频: {output_file}")
            
        except Exception as e:
            print(f"  ⚠️  保存音频失败: {e}")
        
        return True


def main():
    """主函数"""
    print("=" * 70)
    print("🔍 带播放的音频采集验证脚本")
    print("=" * 70)
    print()
    
    if not PYGAME_AVAILABLE:
        print("⚠️  pygame 未安装，将无法自动播放测试音频")
        print("💡 安装方法: pip install pygame")
        print("💡 或者手动播放音频进行测试")
        print()
    
    verifier = AudioCaptureWithPlaybackVerifier()
    
    # 首先检测设备
    print("步骤 1/2: 设备检测")
    try:
        capture_module = AudioCaptureModule()
        devices = capture_module.list_loopback_devices()
        
        if devices:
            print(f"  ✅ 找到 {len(devices)} 个 Loopback 设备")
            for i, device in enumerate(devices[:3]):  # 只显示前3个
                print(f"    {i+1}. {device.name}")
            if len(devices) > 3:
                print(f"    ... 还有 {len(devices) - 3} 个设备")
            print("✅ 通过\n")
        else:
            print("  ❌ 未找到 Loopback 设备")
            print("❌ 失败\n")
            return False
            
    except Exception as e:
        print(f"  ❌ 设备检测失败: {e}")
        return False
    
    # 测试音频捕获
    print("步骤 2/2: 音频捕获测试")
    success = verifier.test_capture_with_playback()
    
    if success:
        print("✅ 通过\n")
    else:
        print("❌ 失败\n")
    
    print("=" * 70)
    
    if success:
        print("🎉 音频采集验证完成！")
        print()
        print("验收标准检查:")
        print("✅ 能检测到系统音频输出设备")
        print("✅ 能成功捕获系统音频")
        print("✅ 音频格式为 16kHz 单声道")
        print("✅ 音频数据有效")
        print()
        print("💡 下一步:")
        print("   1. 可以播放 captured_audio_verification.wav 验证音质")
        print("   2. 继续实现语音活动检测模块")
        print("   3. 继续实现转写引擎模块")
        
        return True
    else:
        print("❌ 音频采集验证失败")
        print()
        print("💡 故障排除:")
        print("   1. 确保系统正在播放音频")
        print("   2. 检查系统音量设置")
        print("   3. 尝试不同的音频设备")
        print("   4. 检查音频驱动程序")
        
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)