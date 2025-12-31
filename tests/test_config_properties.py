# 配置管理属性测试
"""
本模块包含配置管理的属性测试，验证配置验证的完整性。
"""

import pytest
from hypothesis import given, strategies as st, settings
from pathlib import Path
import tempfile
import os

from src.config import ConfigManager
from src.models import (
    AppConfig, AudioConfig, SegmentConfig, VADConfig, 
    ModelConfig, OutputConfig
)


# ============================================================================
# 策略定义 - 用于生成测试数据
# ============================================================================

# 有效值策略
valid_sample_rates = st.integers(min_value=8000, max_value=48000)
valid_channels = st.sampled_from([1, 2])
valid_device_indices = st.one_of(st.none(), st.integers(min_value=0, max_value=100))

valid_segment_durations = st.floats(min_value=1.5, max_value=3.0)
valid_overlaps = st.floats(min_value=0.0, max_value=1.0)

valid_vad_thresholds = st.floats(min_value=0.0, max_value=1.0)

valid_model_sizes = st.sampled_from(["tiny", "base", "small", "medium", "large-v2", "large-v3"])
valid_devices = st.sampled_from(["cpu", "cuda"])
valid_compute_types = st.sampled_from(["int8", "float16", "float32"])

valid_websocket_ports = st.one_of(st.none(), st.integers(min_value=1, max_value=65535))
valid_file_paths = st.one_of(st.none(), st.text(min_size=1).filter(lambda x: x.strip()))

# 无效值策略
invalid_sample_rates = st.integers(max_value=0)
invalid_channels = st.integers().filter(lambda x: x not in [1, 2])
invalid_device_indices = st.integers(max_value=-1)

invalid_segment_durations = st.one_of(
    st.floats(max_value=1.4),
    st.floats(min_value=3.1)
).filter(lambda x: not (1.5 <= x <= 3.0))

invalid_overlaps_negative = st.floats(max_value=-0.1)

invalid_vad_thresholds = st.one_of(
    st.floats(max_value=-0.1),
    st.floats(min_value=1.1)
).filter(lambda x: not (0.0 <= x <= 1.0))

invalid_model_sizes = st.text().filter(
    lambda x: x not in ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
)
invalid_devices = st.text().filter(lambda x: x not in ["cpu", "cuda"])
invalid_compute_types = st.text().filter(lambda x: x not in ["int8", "float16", "float32"])

invalid_websocket_ports = st.integers().filter(lambda x: not (1 <= x <= 65535))
invalid_file_paths_empty = st.just("")


# 有效配置策略
@st.composite
def valid_audio_config(draw):
    """生成有效的音频配置"""
    return AudioConfig(
        device_index=draw(valid_device_indices),
        sample_rate=draw(valid_sample_rates),
        channels=draw(valid_channels)
    )


@st.composite
def valid_segment_config(draw):
    """生成有效的分段配置"""
    duration = draw(valid_segment_durations)
    # 确保重叠时长小于分段时长
    max_overlap = min(duration - 0.1, 1.0)
    overlap = draw(st.floats(min_value=0.0, max_value=max_overlap))
    return SegmentConfig(duration=duration, overlap=overlap)


@st.composite
def valid_vad_config(draw):
    """生成有效的VAD配置"""
    return VADConfig(
        enabled=draw(st.booleans()),
        threshold=draw(valid_vad_thresholds)
    )


@st.composite
def valid_model_config(draw):
    """生成有效的模型配置"""
    return ModelConfig(
        size=draw(valid_model_sizes),
        device=draw(valid_devices),
        compute_type=draw(valid_compute_types),
        model_path=draw(st.one_of(st.none(), st.text())),
        local_files_only=draw(st.booleans()),
        language=draw(st.one_of(st.none(), st.text(min_size=2, max_size=5)))
    )


@st.composite
def valid_output_config(draw):
    """生成有效的输出配置"""
    return OutputConfig(
        console=draw(st.booleans()),
        file_path=draw(valid_file_paths),
        websocket_port=draw(valid_websocket_ports)
    )


@st.composite
def valid_app_config(draw):
    """生成有效的应用配置"""
    return AppConfig(
        audio=draw(valid_audio_config()),
        segment=draw(valid_segment_config()),
        vad=draw(valid_vad_config()),
        model=draw(valid_model_config()),
        output=draw(valid_output_config())
    )


# ============================================================================
# 属性测试
# ============================================================================

@settings(max_examples=100)
@given(valid_app_config())
def test_property_9_valid_config_passes_validation(config):
    """
    属性 9: 配置验证完整性 - 有效配置部分
    Feature: local-audio-transcription, Property 9: 配置验证完整性
    
    对于任意有效的系统配置，验证函数应通过验证（返回空错误列表）
    **验证: 需求 6.6**
    """
    errors = ConfigManager.validate(config)
    assert errors == [], f"有效配置不应产生验证错误，但得到: {errors}"


@settings(max_examples=100)
@given(st.one_of(
    # 无效音频配置
    st.builds(AppConfig, audio=st.builds(AudioConfig, sample_rate=invalid_sample_rates)),
    st.builds(AppConfig, audio=st.builds(AudioConfig, channels=invalid_channels)),
    st.builds(AppConfig, audio=st.builds(AudioConfig, device_index=invalid_device_indices)),
    
    # 无效分段配置
    st.builds(AppConfig, segment=st.builds(SegmentConfig, duration=invalid_segment_durations)),
    st.builds(AppConfig, segment=st.builds(SegmentConfig, overlap=invalid_overlaps_negative)),
    
    # 无效VAD配置
    st.builds(AppConfig, vad=st.builds(VADConfig, threshold=invalid_vad_thresholds)),
    
    # 无效模型配置
    st.builds(AppConfig, model=st.builds(ModelConfig, size=invalid_model_sizes)),
    st.builds(AppConfig, model=st.builds(ModelConfig, device=invalid_devices)),
    st.builds(AppConfig, model=st.builds(ModelConfig, compute_type=invalid_compute_types)),
    
    # 无效输出配置
    st.builds(AppConfig, output=st.builds(OutputConfig, websocket_port=invalid_websocket_ports)),
    st.builds(AppConfig, output=st.builds(OutputConfig, file_path=invalid_file_paths_empty)),
))
def test_property_9_invalid_config_fails_validation(config):
    """
    属性 9: 配置验证完整性 - 无效配置部分
    Feature: local-audio-transcription, Property 9: 配置验证完整性
    
    对于任意无效的系统配置，验证函数应检测错误（返回非空错误列表）
    **验证: 需求 6.6**
    """
    errors = ConfigManager.validate(config)
    assert len(errors) > 0, f"无效配置应产生验证错误，但验证通过了: {config}"


@settings(max_examples=50)
@given(valid_segment_durations, st.floats(min_value=0.0, max_value=5.0))
def test_property_9_overlap_duration_validation(duration, overlap):
    """
    属性 9: 配置验证完整性 - 重叠时长验证
    Feature: local-audio-transcription, Property 9: 配置验证完整性
    
    重叠时长必须小于分段时长的验证逻辑
    **验证: 需求 6.6**
    """
    config = AppConfig(segment=SegmentConfig(duration=duration, overlap=overlap))
    errors = ConfigManager.validate(config)
    
    if overlap >= duration:
        # 重叠时长大于等于分段时长应该产生错误
        assert any("重叠时长必须小于分段时长" in error for error in errors), \
            f"重叠时长 {overlap} >= 分段时长 {duration} 应产生验证错误"
    elif overlap < 0:
        # 负重叠时长应该产生错误
        assert any("重叠时长不能为负数" in error for error in errors), \
            f"负重叠时长 {overlap} 应产生验证错误"
    else:
        # 有效重叠时长不应产生相关错误
        overlap_errors = [error for error in errors if "重叠" in error]
        assert len(overlap_errors) == 0, \
            f"有效重叠时长 {overlap} < 分段时长 {duration} 不应产生重叠相关错误: {overlap_errors}"


# ============================================================================
# 辅助测试 - 验证特定边界情况
# ============================================================================

def test_boundary_values():
    """测试边界值的验证行为"""
    # 测试分段时长边界
    config_min = AppConfig(segment=SegmentConfig(duration=1.5, overlap=0.0))
    assert ConfigManager.validate(config_min) == []
    
    config_max = AppConfig(segment=SegmentConfig(duration=3.0, overlap=0.0))
    assert ConfigManager.validate(config_max) == []
    
    config_below_min = AppConfig(segment=SegmentConfig(duration=1.4, overlap=0.0))
    errors = ConfigManager.validate(config_below_min)
    assert any("分段时长必须在 1.5-3.0 秒范围内" in error for error in errors)
    
    config_above_max = AppConfig(segment=SegmentConfig(duration=3.1, overlap=0.0))
    errors = ConfigManager.validate(config_above_max)
    assert any("分段时长必须在 1.5-3.0 秒范围内" in error for error in errors)


def test_vad_threshold_boundaries():
    """测试VAD阈值边界值"""
    config_min = AppConfig(vad=VADConfig(threshold=0.0))
    assert ConfigManager.validate(config_min) == []
    
    config_max = AppConfig(vad=VADConfig(threshold=1.0))
    assert ConfigManager.validate(config_max) == []
    
    config_below = AppConfig(vad=VADConfig(threshold=-0.1))
    errors = ConfigManager.validate(config_below)
    assert any("VAD 阈值必须在 0.0-1.0 范围内" in error for error in errors)
    
    config_above = AppConfig(vad=VADConfig(threshold=1.1))
    errors = ConfigManager.validate(config_above)
    assert any("VAD 阈值必须在 0.0-1.0 范围内" in error for error in errors)


def test_websocket_port_boundaries():
    """测试WebSocket端口边界值"""
    config_min = AppConfig(output=OutputConfig(websocket_port=1))
    assert ConfigManager.validate(config_min) == []
    
    config_max = AppConfig(output=OutputConfig(websocket_port=65535))
    assert ConfigManager.validate(config_max) == []
    
    config_zero = AppConfig(output=OutputConfig(websocket_port=0))
    errors = ConfigManager.validate(config_zero)
    assert any("WebSocket 端口必须在 1-65535 范围内" in error for error in errors)
    
    config_above = AppConfig(output=OutputConfig(websocket_port=65536))
    errors = ConfigManager.validate(config_above)
    assert any("WebSocket 端口必须在 1-65535 范围内" in error for error in errors)