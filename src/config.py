# 配置管理模块
"""
本模块提供配置文件的加载、保存、验证和默认配置创建功能。
支持 YAML 格式的配置文件，包含完整的参数验证。
"""

import yaml
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import asdict

from models import (
    AppConfig, AudioConfig, SegmentConfig, VADConfig, 
    ModelConfig, OutputConfig, ErrorCode, SystemError, ErrorSeverity
)


class ConfigManager:
    """配置管理器"""
    
    @staticmethod
    def load(config_path: Path) -> AppConfig:
        """
        从 YAML 文件加载配置
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            AppConfig: 加载的配置对象
            
        Raises:
            SystemError: 配置文件不存在、解析失败或验证失败
        """
        if not config_path.exists():
            raise SystemError(
                code=ErrorCode.CONFIG_FILE_NOT_FOUND,
                severity=ErrorSeverity.ERROR,
                message=f"配置文件不存在: {config_path}",
                recoverable=True
            )
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            if config_data is None:
                config_data = {}
            
            # 创建配置对象
            config = ConfigManager._dict_to_config(config_data)
            
            # 验证配置
            validation_errors = ConfigManager.validate(config)
            if validation_errors:
                raise SystemError(
                    code=ErrorCode.CONFIG_VALIDATION_ERROR,
                    severity=ErrorSeverity.ERROR,
                    message="配置验证失败",
                    details="; ".join(validation_errors),
                    recoverable=True
                )
            
            return config
            
        except yaml.YAMLError as e:
            raise SystemError(
                code=ErrorCode.CONFIG_PARSE_ERROR,
                severity=ErrorSeverity.ERROR,
                message="配置文件解析失败",
                details=str(e),
                recoverable=True
            )
        except Exception as e:
            if isinstance(e, SystemError):
                raise
            raise SystemError(
                code=ErrorCode.CONFIG_PARSE_ERROR,
                severity=ErrorSeverity.ERROR,
                message="配置加载失败",
                details=str(e),
                recoverable=True
            )
    
    @staticmethod
    def save(config: AppConfig, config_path: Path) -> None:
        """
        保存配置到 YAML 文件
        
        Args:
            config: 要保存的配置对象
            config_path: 配置文件路径
            
        Raises:
            SystemError: 文件写入失败
        """
        try:
            # 确保目录存在
            config_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 转换为字典
            config_dict = asdict(config)
            
            # 写入文件
            with open(config_path, 'w', encoding='utf-8') as f:
                yaml.dump(
                    config_dict, 
                    f, 
                    default_flow_style=False,
                    allow_unicode=True,
                    indent=2,
                    sort_keys=False
                )
                
        except Exception as e:
            raise SystemError(
                code=ErrorCode.OUTPUT_FILE_ERROR,
                severity=ErrorSeverity.ERROR,
                message="配置文件保存失败",
                details=str(e),
                recoverable=True
            )
    
    @staticmethod
    def validate(config: AppConfig) -> List[str]:
        """
        验证配置参数
        
        Args:
            config: 要验证的配置对象
            
        Returns:
            List[str]: 错误信息列表，空列表表示验证通过
        """
        errors = []
        
        # 验证音频配置
        if config.audio.sample_rate <= 0:
            errors.append("音频采样率必须大于 0")
        
        if config.audio.channels not in [1, 2]:
            errors.append("音频声道数必须为 1 或 2")
        
        if config.audio.device_index is not None and config.audio.device_index < 0:
            errors.append("音频设备索引不能为负数")
        
        # 验证分段配置
        if not (1.5 <= config.segment.duration <= 3.0):
            errors.append("分段时长必须在 1.5-3.0 秒范围内")
        
        if config.segment.overlap < 0:
            errors.append("重叠时长不能为负数")
        
        if config.segment.overlap >= config.segment.duration:
            errors.append("重叠时长必须小于分段时长")
        
        # 验证 VAD 配置
        if not (0.0 <= config.vad.threshold <= 1.0):
            errors.append("VAD 阈值必须在 0.0-1.0 范围内")
        
        # 验证模型配置
        valid_model_sizes = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
        if config.model.size not in valid_model_sizes:
            errors.append(f"模型大小必须是以下之一: {', '.join(valid_model_sizes)}")
        
        valid_devices = ["cpu", "cuda"]
        if config.model.device not in valid_devices:
            errors.append(f"设备类型必须是以下之一: {', '.join(valid_devices)}")
        
        valid_compute_types = ["int8", "float16", "float32"]
        if config.model.compute_type not in valid_compute_types:
            errors.append(f"计算类型必须是以下之一: {', '.join(valid_compute_types)}")
        
        # 验证输出配置
        if config.output.websocket_port is not None:
            if not (1 <= config.output.websocket_port <= 65535):
                errors.append("WebSocket 端口必须在 1-65535 范围内")
        
        if config.output.file_path is not None:
            if not config.output.file_path.strip():
                errors.append("文件路径不能为空字符串")
        
        return errors
    
    @staticmethod
    def create_default(config_path: Path) -> None:
        """
        创建默认配置文件
        
        Args:
            config_path: 配置文件路径
            
        Raises:
            SystemError: 文件创建失败
        """
        default_config = AppConfig()
        ConfigManager.save(default_config, config_path)
    
    @staticmethod
    def _dict_to_config(config_data: Dict[str, Any]) -> AppConfig:
        """
        将字典转换为配置对象
        
        Args:
            config_data: 配置字典
            
        Returns:
            AppConfig: 配置对象
        """
        # 音频配置
        audio_data = config_data.get('audio', {})
        audio_config = AudioConfig(
            device_index=audio_data.get('device_index'),
            sample_rate=audio_data.get('sample_rate', 16000),
            channels=audio_data.get('channels', 1)
        )
        
        # 分段配置
        segment_data = config_data.get('segment', {})
        segment_config = SegmentConfig(
            duration=segment_data.get('duration', 2.0),
            overlap=segment_data.get('overlap', 0.5)
        )
        
        # VAD 配置
        vad_data = config_data.get('vad', {})
        vad_config = VADConfig(
            enabled=vad_data.get('enabled', True),
            threshold=vad_data.get('threshold', 0.5)
        )
        
        # 模型配置
        model_data = config_data.get('model', {})
        model_config = ModelConfig(
            size=model_data.get('size', 'base'),
            device=model_data.get('device', 'cpu'),
            compute_type=model_data.get('compute_type', 'int8'),
            model_path=model_data.get('model_path'),
            local_files_only=model_data.get('local_files_only', True),
            language=model_data.get('language')
        )
        
        # 输出配置
        output_data = config_data.get('output', {})
        output_config = OutputConfig(
            console=output_data.get('console', True),
            file_path=output_data.get('file_path'),
            websocket_port=output_data.get('websocket_port')
        )
        
        return AppConfig(
            audio=audio_config,
            segment=segment_config,
            vad=vad_config,
            model=model_config,
            output=output_config
        )