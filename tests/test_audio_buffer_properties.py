"""
AudioBuffer 属性测试

测试音频缓冲区的正确性属性。
"""

import numpy as np
import pytest
from hypothesis import given, strategies as st, settings

from src.audio.buffer import AudioBuffer


@settings(max_examples=100)
@given(
    audio_data=st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=16000  # 最多1秒的音频数据
    ),
    buffer_duration=st.floats(min_value=2.0, max_value=10.0),
    sample_rate=st.integers(min_value=8000, max_value=48000)
)
def test_audio_buffer_data_integrity(audio_data, buffer_duration, sample_rate):
    """
    属性 2: 音频缓冲区数据完整性
    Feature: local-audio-transcription, Property 2: 音频缓冲区数据完整性
    
    对于任意写入缓冲区的音频数据，在缓冲区未溢出的情况下，
    读取的数据应与写入的数据完全一致。
    """
    # 创建缓冲区
    buffer = AudioBuffer(max_duration_seconds=buffer_duration, sample_rate=sample_rate)
    
    # 转换为 numpy 数组
    audio_array = np.array(audio_data, dtype=np.float32)
    
    # 确保数据不会导致缓冲区溢出
    max_samples = int(buffer_duration * sample_rate)
    if len(audio_array) > max_samples:
        audio_array = audio_array[:max_samples]
    
    # 写入数据
    buffer.write(audio_array)
    
    # 验证可用样本数正确
    assert buffer.available_samples() == len(audio_array)
    
    # 读取数据
    read_data = buffer.read(len(audio_array))
    
    # 验证读取的数据与写入的数据完全一致
    assert read_data is not None
    np.testing.assert_array_equal(read_data, audio_array)
    
    # 验证读取后缓冲区为空
    assert buffer.available_samples() == 0


@settings(max_examples=100)
@given(
    audio_chunks=st.lists(
        st.lists(
            st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            min_size=1,
            max_size=1000
        ),
        min_size=1,
        max_size=10
    ),
    buffer_duration=st.floats(min_value=5.0, max_value=20.0)
)
def test_audio_buffer_multiple_writes_integrity(audio_chunks, buffer_duration):
    """
    测试多次写入的数据完整性
    
    验证多次写入小块数据后，读取的数据顺序和内容正确。
    """
    buffer = AudioBuffer(max_duration_seconds=buffer_duration, sample_rate=16000)
    
    # 将所有音频块连接起来
    all_audio = []
    total_samples = 0
    max_samples = int(buffer_duration * 16000)
    
    for chunk in audio_chunks:
        chunk_array = np.array(chunk, dtype=np.float32)
        if total_samples + len(chunk_array) <= max_samples:
            all_audio.extend(chunk)
            total_samples += len(chunk_array)
            buffer.write(chunk_array)
        else:
            # 如果会溢出，只写入部分数据
            remaining = max_samples - total_samples
            if remaining > 0:
                partial_chunk = chunk[:remaining]
                all_audio.extend(partial_chunk)
                buffer.write(np.array(partial_chunk, dtype=np.float32))
            break
    
    if not all_audio:
        return  # 跳过空数据的情况
    
    expected_data = np.array(all_audio, dtype=np.float32)
    
    # 验证可用样本数
    assert buffer.available_samples() == len(expected_data)
    
    # 读取所有数据
    read_data = buffer.read(len(expected_data))
    
    # 验证数据完整性
    assert read_data is not None
    np.testing.assert_array_equal(read_data, expected_data)


@settings(max_examples=100)
@given(
    audio_data=st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=10,
        max_size=1000
    ),
    peek_size=st.integers(min_value=1, max_value=100)
)
def test_audio_buffer_peek_integrity(audio_data, peek_size):
    """
    测试 peek 操作的数据完整性
    
    验证 peek 操作不会修改缓冲区状态，且返回正确的数据。
    """
    buffer = AudioBuffer(max_duration_seconds=10.0, sample_rate=16000)
    audio_array = np.array(audio_data, dtype=np.float32)
    
    # 写入数据
    buffer.write(audio_array)
    initial_available = buffer.available_samples()
    
    # 调整 peek 大小，不超过可用数据
    actual_peek_size = min(peek_size, len(audio_array))
    
    # Peek 数据
    peeked_data = buffer.peek(actual_peek_size)
    
    # 验证 peek 不改变可用样本数
    assert buffer.available_samples() == initial_available
    
    # 验证 peek 返回正确的数据
    assert peeked_data is not None
    expected_peek = audio_array[:actual_peek_size]
    np.testing.assert_array_equal(peeked_data, expected_peek)
    
    # 验证后续读取的数据与 peek 的数据一致
    read_data = buffer.read(actual_peek_size)
    assert read_data is not None
    np.testing.assert_array_equal(read_data, peeked_data)


@settings(max_examples=100)
@given(
    data_types=st.lists(
        st.one_of(
            st.just(np.int16),
            st.just(np.int32),
            st.just(np.float32),
            st.just(np.float64)
        ),
        min_size=1,
        max_size=5
    )
)
def test_audio_buffer_type_conversion(data_types):
    """
    测试不同数据类型的自动转换
    
    验证缓冲区能正确处理不同的 numpy 数据类型。
    """
    buffer = AudioBuffer(max_duration_seconds=5.0, sample_rate=16000)
    
    for dtype in data_types:
        # 生成测试数据
        if dtype in [np.int16, np.int32]:
            # 整数类型，使用合适的范围
            if dtype == np.int16:
                test_data = np.array([100, -200, 300, -400, 500], dtype=dtype)
            else:
                test_data = np.array([1000, -2000, 3000, -4000, 5000], dtype=dtype)
        else:
            # 浮点类型
            test_data = np.array([0.1, -0.2, 0.3, -0.4, 0.5], dtype=dtype)
        
        # 清空缓冲区
        buffer.clear()
        
        # 写入数据
        buffer.write(test_data)
        
        # 读取数据
        read_data = buffer.read(len(test_data))
        
        # 验证数据被正确转换为 float32
        assert read_data is not None
        assert read_data.dtype == np.float32
        
        # 验证数值正确（考虑类型转换的精度）
        expected = test_data.astype(np.float32)
        np.testing.assert_array_almost_equal(read_data, expected, decimal=5)