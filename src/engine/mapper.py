"""
HIS编码到医保编码的映射引擎
支持精确匹配和模糊匹配（规格差异如 10ml vs 10mL）
"""
import re
from typing import Optional
from src.mapping_table import MappingTable


class CodeMapper:
    """HIS编码到医保编码的映射器"""

    def __init__(self, mapping_table: MappingTable):
        """
        初始化映射器

        Args:
            mapping_table: 医保编码对照表实例
        """
        self.mapping_table = mapping_table

    def find_insurance_code(self, his_code: str) -> Optional[dict]:
        """
        根据HIS编码查找医保编码

        Args:
            his_code: HIS项目编码

        Returns:
            对照表条目（含 insurance_code 等），未找到返回 None
        """
        # 精确匹配
        result = self.mapping_table.find_by_hospital_code(his_code)
        if result:
            return result

        # 模糊匹配：去除前后空白、大小写无关
        his_code_clean = his_code.strip().upper()
        for item in self.mapping_table.get_all():
            hosp_code = item.get("hospital_code", "")
            if hosp_code.strip().upper() == his_code_clean:
                return item

        return None

    def find_his_code(self, insurance_code: str) -> Optional[dict]:
        """
        根据医保编码反向查找HIS编码

        Args:
            insurance_code: 医保项目编码

        Returns:
            对照表条目（含 hospital_code 等），未找到返回 None
        """
        # 精确匹配
        result = self.mapping_table.find_by_insurance_code(insurance_code)
        if result:
            return result

        # 模糊匹配
        ins_code_clean = insurance_code.strip().upper()
        for item in self.mapping_table.get_all():
            ins_code = item.get("insurance_code", "")
            if ins_code.strip().upper() == ins_code_clean:
                return item

        return None

    def normalize_spec(self, spec: str) -> str:
        """
        规格字符串标准化：去除空格、转为小写、提取数字+单位

        Args:
            spec: 规格字符串，如 "10ml", "10 mL", "10 毫升"

        Returns:
            标准化后的规格字符串
        """
        if not spec:
            return ""
        # 去除空格
        spec = re.sub(r"\s+", "", spec)
        # 转小写
        spec = spec.lower()
        # 单位映射（中文到英文）
        unit_map = {
            "毫升": "ml",
            "立方厘米": "ml",
            "cc": "ml",
            "克": "g",
            "毫克": "mg",
            "微克": "ug",
            "单位": "u",
            "国际单位": "iu",
        }
        for cn, en in unit_map.items():
            spec = spec.replace(cn, en)
        return spec

    def extract_number_and_unit(self, spec: str) -> tuple[Optional[float], str]:
        """
        从规格字符串中提取数字和单位

        Args:
            spec: 规格字符串，如 "10ml", "5mg"

        Returns:
            (数字, 单位) 元组，如 (10.0, "ml")
        """
        spec = self.normalize_spec(spec)
        # 匹配数字部分（支持小数）
        match = re.match(r"([0-9.]+)([a-z%]+)", spec)
        if match:
            number = float(match.group(1))
            unit = match.group(2)
            return number, unit
        return None, ""

    def fuzzy_match_spec(self, spec1: str, spec2: str, tolerance: float = 0.01) -> bool:
        """
        模糊匹配两个规格字符串

        Args:
            spec1: 规格字符串1
            spec2: 规格字符串2
            tolerance: 数字容差（默认1%）

        Returns:
            是否匹配
        """
        # 提取数字和单位
        num1, unit1 = self.extract_number_and_unit(spec1)
        num2, unit2 = self.extract_number_and_unit(spec2)

        # 单位必须相同
        if unit1 != unit2:
            return False

        # 数字在容差范围内
        if num1 is not None and num2 is not None:
            diff = abs(num1 - num2)
            avg = (num1 + num2) / 2
            if avg > 0 and diff / avg <= tolerance:
                return True
            # 绝对容差（适用于极小数值）
            if diff <= 0.1:
                return True

        return False

    def is_mappable(self, his_code: str) -> bool:
        """
        判断HIS编码是否可映射

        Args:
            his_code: HIS项目编码

        Returns:
            是否可在对照表中找到
        """
        return self.find_insurance_code(his_code) is not None

    def get_mapping_info(self, his_code: str) -> Optional[dict]:
        """
        获取映射详细信息

        Args:
            his_code: HIS项目编码

        Returns:
            包含映射信息的字典，未找到返回 None
        """
        mapping = self.find_insurance_code(his_code)
        if not mapping:
            return None

        return {
            "his_code": his_code,
            "insurance_code": mapping.get("insurance_code"),
            "insurance_name": mapping.get("insurance_name"),
            "category": mapping.get("category"),
            "pay_status": mapping.get("pay_status"),
            "remark": mapping.get("remark"),
        }


def create_mapper(mapping_table: MappingTable) -> CodeMapper:
    """
    创建映射器的便捷函数

    Args:
        mapping_table: 医保编码对照表实例

    Returns:
        CodeMapper 实例
    """
    return CodeMapper(mapping_table)
