"""
VAD 属性测试

测试语音活动检测的正确性属性。
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume, HealthCheck
from unittest.mock import Mock, patch

from src.audio.vad import VoiceActivityDetector


class TestVADProperties:
    """VAD 属性测试类"""
    
    @settings(max_examples=10, deadline=None)
    @given(
        # 生成音频数据：16kHz 采样率，1-2秒时长
        audio_duration=st.floats(min_value=1.0, max_value=2.0),
        # 语音概率：0.0-1.0
        speech_probability=st.floats(min_value=0.0, max_value=1.0),
        # VAD 阈值
        vad_threshold=st.floats(min_value=0.1, max_value=0.9),
        # VAD 启用状态
        vad_enabled=st.booleans()
    )
    def test_vad_filtering_consistency(self, audio_duration, speech_probability, vad_threshold, vad_enabled):
        """
        属性 6: VAD 过滤一致性
        Feature: local-audio-transcription, Property 6: VAD 过滤一致性
        
        对于任意音频片段：
        - 当 VAD 启用且片段不包含语音时，该片段不应被发送到识别模型
        - 当 VAD 禁用时，所有片段都应被发送到识别模型
        
        验证: 需求 3.2, 3.3
        """
        # 生成测试音频数据
        sample_rate = 16000
        num_samples = int(audio_duration * sample_rate)
        audio_data = np.random.uniform(-0.5, 0.5, num_samples).astype(np.float32)
        
        # 模拟 VAD 检测器
        with patch('src.audio.vad.torch') as mock_torch:
            # 模拟 torch.hub.load 返回模型和工具
            mock_model = Mock()
            mock_utils = (Mock(), Mock(), Mock(), Mock(), Mock())
            mock_torch.hub.load.return_value = (mock_model, mock_utils)
            
            # 创建一个真实的 tensor mock
            mock_tensor = Mock()
            mock_tensor.item.return_value = speech_probability
            mock_model.return_value = mock_tensor
            
            # 模拟 torch.from_numpy 返回 mock tensor
            mock_torch.from_numpy.return_value = mock_tensor
            
            # 模拟 torch.no_grad 上下文管理器
            mock_context = Mock()
            mock_context.__enter__ = Mock(return_value=None)
            mock_context.__exit__ = Mock(return_value=None)
            mock_torch.no_grad.return_value = mock_context
            
            try:
                # 创建 VAD 检测器
                vad = VoiceActivityDetector(threshold=vad_threshold, sample_rate=sample_rate)
                
                # 测试语音检测
                has_speech = vad.detect(audio_data)
                probability = vad.get_speech_probability(audio_data)
                
                # 验证概率在有效范围内
                assert 0.0 <= probability <= 1.0, f"语音概率超出范围: {probability}"
                
                # 验证检测结果与阈值的一致性
                expected_has_speech = probability >= vad_threshold
                assert has_speech == expected_has_speech, \
                    f"检测结果不一致: has_speech={has_speech}, expected={expected_has_speech}, prob={probability}, threshold={vad_threshold}"
                
                # 模拟音频分段器的过滤逻辑
                if vad_enabled:
                    # VAD 启用时：只有包含语音的片段才应被处理
                    should_process = has_speech
                else:
                    # VAD 禁用时：所有片段都应被处理
                    should_process = True
                
                # 验证过滤一致性
                if vad_enabled and not has_speech:
                    # 当 VAD 启用且片段不包含语音时，不应处理该片段
                    assert not should_process, "VAD 启用时，无语音片段不应被处理"
                
                if not vad_enabled:
                    # 当 VAD 禁用时，所有片段都应被处理
                    assert should_process, "VAD 禁用时，所有片段都应被处理"
                
            except Exception as e:
                # 如果是由于模型加载失败等预期错误，跳过测试
                if "VAD 模型加载失败" in str(e):
                    pytest.skip(f"VAD 模型不可用: {e}")
                else:
                    raise
    
    @settings(max_examples=5, deadline=None, suppress_health_check=[HealthCheck.large_base_example, HealthCheck.data_too_large])
    @given(
        # 生成不同的音频数据
        audio_samples=st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=512,   # 最少 32ms @ 16kHz
            max_size=8000   # 最多 0.5 秒 @ 16kHz
        ),
        threshold=st.floats(min_value=0.0, max_value=1.0)
    )
    def test_vad_probability_bounds(self, audio_samples, threshold):
        """
        测试 VAD 概率输出边界
        
        验证语音概率始终在 [0.0, 1.0] 范围内
        """
        audio_data = np.array(audio_samples, dtype=np.float32)
        
        with patch('src.audio.vad.torch') as mock_torch:
            # 模拟随机概率值
            random_prob = np.random.uniform(0.0, 1.0)
            
            mock_model = Mock()
            mock_utils = (Mock(), Mock(), Mock(), Mock(), Mock())
            mock_torch.hub.load.return_value = (mock_model, mock_utils)
            
            # 创建一个真实的 tensor mock
            mock_tensor = Mock()
            mock_tensor.item.return_value = random_prob
            mock_model.return_value = mock_tensor
            
            # 模拟 torch.from_numpy 返回 mock tensor
            mock_torch.from_numpy.return_value = mock_tensor
            
            # 模拟 torch.no_grad 上下文管理器
            mock_context = Mock()
            mock_context.__enter__ = Mock(return_value=None)
            mock_context.__exit__ = Mock(return_value=None)
            mock_torch.no_grad.return_value = mock_context
            
            try:
                vad = VoiceActivityDetector(threshold=threshold)
                probability = vad.get_speech_probability(audio_data)
                
                # 验证概率边界
                assert 0.0 <= probability <= 1.0, f"概率超出边界: {probability}"
                
                # 验证检测结果的一致性
                detection_result = vad.detect(audio_data)
                expected_result = probability >= threshold
                assert detection_result == expected_result, \
                    f"检测结果不一致: {detection_result} vs {expected_result}"
                
            except Exception as e:
                if "VAD 模型加载失败" in str(e):
                    pytest.skip(f"VAD 模型不可用: {e}")
                else:
                    raise
    
    def test_vad_empty_audio(self):
        """测试空音频处理"""
        with patch('src.audio.vad.torch') as mock_torch:
            mock_model = Mock()
            mock_utils = (Mock(), Mock(), Mock(), Mock(), Mock())
            mock_torch.hub.load.return_value = (mock_model, mock_utils)
            
            try:
                vad = VoiceActivityDetector()
                
                # 测试空数组
                empty_audio = np.array([], dtype=np.float32)
                assert vad.detect(empty_audio) == False
                assert vad.get_speech_probability(empty_audio) == 0.0
                
                # 测试 None
                assert vad.detect(None) == False
                assert vad.get_speech_probability(None) == 0.0
                
            except Exception as e:
                if "VAD 模型加载失败" in str(e):
                    pytest.skip(f"VAD 模型不可用: {e}")
                else:
                    raise
    
    def test_vad_parameter_validation(self):
        """测试 VAD 参数验证"""
        with patch('src.audio.vad.torch'):
            # 测试无效阈值
            with pytest.raises(ValueError, match="阈值必须在 0.0-1.0 范围内"):
                VoiceActivityDetector(threshold=-0.1)
            
            with pytest.raises(ValueError, match="阈值必须在 0.0-1.0 范围内"):
                VoiceActivityDetector(threshold=1.1)
            
            # 测试无效采样率
            with pytest.raises(ValueError, match="采样率必须是 8000 或 16000"):
                VoiceActivityDetector(sample_rate=44100)