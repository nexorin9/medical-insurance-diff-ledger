"""
医保编码对照表加载与查询模块
支持按 hospital_code 和 insurance_code 双索引
"""

import yaml
from pathlib import Path
from typing import Optional


class MappingTable:
    """医保编码对照表"""

    def __init__(self, yaml_path: str):
        """
        初始化对照表

        Args:
            yaml_path: YAML 文件路径
        """
        self.yaml_path = Path(yaml_path)
        self.mappings: list[dict] = []
        self._by_hospital_code: dict[str, dict] = {}
        self._by_insurance_code: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """加载 YAML 文件并构建索引"""
        with open(self.yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.mappings = data.get("mappings", [])

        # 构建双索引
        for item in self.mappings:
            hosp_code = item.get("hospital_code")
            ins_code = item.get("insurance_code")
            if hosp_code:
                self._by_hospital_code[hosp_code] = item
            if ins_code:
                self._by_insurance_code[ins_code] = item

    def find_by_hospital_code(self, hospital_code: str) -> Optional[dict]:
        """
        根据医院编码查询

        Args:
            hospital_code: 医院项目编码

        Returns:
            对照表条目，未找到返回 None
        """
        return self._by_hospital_code.get(hospital_code)

    def find_by_insurance_code(self, insurance_code: str) -> Optional[dict]:
        """
        根据医保编码查询

        Args:
            insurance_code: 医保项目编码

        Returns:
            对照表条目，未找到返回 None
        """
        return self._by_insurance_code.get(insurance_code)

    def get_all(self) -> list[dict]:
        """返回所有对照表条目"""
        return self.mappings

    def get_by_category(self, category: str) -> list[dict]:
        """
        按类别筛选

        Args:
            category: 类别（药品/诊疗项/材料）

        Returns:
            该类别的所有条目
        """
        return [m for m in self.mappings if m.get("category") == category]

    def get_pay_status(self, hospital_code: str) -> Optional[str]:
        """
        快速获取某医院编码的给付状态

        Args:
            hospital_code: 医院项目编码

        Returns:
            给付状态（可给付/限价/不可给付），未找到返回 None
        """
        item = self.find_by_hospital_code(hospital_code)
        return item.get("pay_status") if item else None


def load_mapping_table(yaml_path: str) -> MappingTable:
    """
    加载对照表的便捷函数

    Args:
        yaml_path: YAML 文件路径

    Returns:
        MappingTable 实例
    """
    return MappingTable(yaml_path)
