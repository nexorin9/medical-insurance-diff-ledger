"""
配置文件管理模块
支持从 .env 或 config.yaml 读取配置
"""
import os
import yaml
from pathlib import Path
from typing import Optional


# 配置项名称
DEFAULT_MAPPING_TABLE = "DEFAULT_MAPPING_TABLE"
DEFAULT_HIS_DATA = "DEFAULT_HIS_DATA"
DEFAULT_INSURANCE_DATA = "DEFAULT_INSURANCE_DATA"
DEFAULT_OUTPUT_DIR = "DEFAULT_OUTPUT_DIR"


class Config:
    """配置类"""

    def __init__(self):
        self.mapping_table: Optional[str] = None
        self.his_data: Optional[str] = None
        self.insurance_data: Optional[str] = None
        self.output_dir: Optional[str] = None

    def get_mapping_table(self) -> Optional[str]:
        return self.mapping_table

    def get_his_data(self) -> Optional[str]:
        return self.his_data

    def get_insurance_data(self) -> Optional[str]:
        return self.insurance_data

    def get_output_dir(self) -> Optional[str]:
        return self.output_dir


def _parse_env_file(env_path: Path) -> dict:
    """
    解析 .env 文件

    Args:
        env_path: .env 文件路径

    Returns:
        配置字典
    """
    config = {}
    if not env_path.exists():
        return config

    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # 跳过空行和注释
            if not line or line.startswith("#"):
                continue
            # 跳过没有等号的行
            if "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            # 去除引号
            if (value.startswith('"') and value.endswith('"')) or \
               (value.startswith("'") and value.endswith("'")):
                value = value[1:-1]
            config[key] = value

    return config


def _parse_yaml_config(yaml_path: Path) -> dict:
    """
    解析 config.yaml 文件

    Args:
        yaml_path: config.yaml 文件路径

    Returns:
        配置字典
    """
    if not yaml_path.exists():
        return {}

    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
        return data if data else {}


def load_config(config_dir: Optional[Path] = None) -> Config:
    """
    加载配置文件

    支持从 .env 或 config.yaml 读取配置，优先使用 .env

    Args:
        config_dir: 配置文件所在目录，默认为项目根目录（src 的父目录）

    Returns:
        Config 实例
    """
    if config_dir is None:
        # 默认为 src 的父目录（即项目根目录）
        config_dir = Path(__file__).parent.parent

    config = Config()

    # 尝试加载 .env 文件
    env_path = config_dir / ".env"
    env_config = _parse_env_file(env_path)

    # 尝试加载 config.yaml
    yaml_path = config_dir / "config.yaml"
    yaml_config = _parse_yaml_config(yaml_path)

    # .env 优先级更高
    if env_config:
        config.mapping_table = env_config.get(DEFAULT_MAPPING_TABLE)
        config.his_data = env_config.get(DEFAULT_HIS_DATA)
        config.insurance_data = env_config.get(DEFAULT_INSURANCE_DATA)
        config.output_dir = env_config.get(DEFAULT_OUTPUT_DIR)
    elif yaml_config:
        config.mapping_table = yaml_config.get(DEFAULT_MAPPING_TABLE)
        config.his_data = yaml_config.get(DEFAULT_HIS_DATA)
        config.insurance_data = yaml_config.get(DEFAULT_INSURANCE_DATA)
        config.output_dir = yaml_config.get(DEFAULT_OUTPUT_DIR)

    return config


def save_config(config_path: Path) -> None:
    """
    生成配置示例文件

    Args:
        config_path: 配置文件路径（.yaml 或 .env）
    """
    config_path = Path(config_path)

    if config_path.suffix == ".env":
        # 生成 .env.example
        content = f"""# 医保结算差异台账配置文件示例
# 复制此文件为 .env 并填入实际路径

# 医保编码对照表路径（YAML）
{DEFAULT_MAPPING_TABLE}=data/insurance_code_mapping.yaml

# 默认 HIS 数据路径（支持 CSV/JSON/Excel）
{DEFAULT_HIS_DATA}=data/his_sample.csv

# 默认医保回执数据路径（支持 CSV/JSON/Excel）
{DEFAULT_INSURANCE_DATA}=data/insurance_sample.csv

# 默认输出目录
{DEFAULT_OUTPUT_DIR}=output/
"""
    else:
        # 生成 config.yaml.example
        content = f"""# 医保结算差异台账配置文件示例
# 复制此文件为 config.yaml 并填入实际路径

# 医保编码对照表路径（YAML）
{DEFAULT_MAPPING_TABLE}: data/insurance_code_mapping.yaml

# 默认 HIS 数据路径（支持 CSV/JSON/Excel）
{DEFAULT_HIS_DATA}: data/his_sample.csv

# 默认医保回执数据路径（支持 CSV/JSON/Excel）
{DEFAULT_INSURANCE_DATA}: data/insurance_sample.csv

# 默认输出目录
{DEFAULT_OUTPUT_DIR}: output/
"""

    with open(config_path, "w", encoding="utf-8") as f:
        f.write(content)


def get_default_config_path(config_dir: Optional[Path] = None) -> Path:
    """
    获取默认配置文件路径

    优先返回 .env，如果不存在则返回 config.yaml

    Args:
        config_dir: 配置目录

    Returns:
        配置文件路径
    """
    if config_dir is None:
        config_dir = Path(__file__).parent.parent

    env_path = config_dir / ".env"
    if env_path.exists():
        return env_path

    yaml_path = config_dir / "config.yaml"
    if yaml_path.exists():
        return yaml_path

    # 都不存在，返回 .env 作为默认
    return env_path


# 便捷函数：获取全局配置实例
_global_config: Optional[Config] = None


def get_config() -> Config:
    """
    获取全局配置实例（单例模式）

    Returns:
        Config 实例
    """
    global _global_config
    if _global_config is None:
        _global_config = load_config()
    return _global_config


def reload_config() -> Config:
    """
    重新加载配置

    Returns:
        新的 Config 实例
    """
    global _global_config
    _global_config = load_config()
    return _global_config