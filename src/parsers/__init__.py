"""解析器模块：统一入口"""
from src.parsers.csv_parser import HisCsvParser, InsuranceCsvParser
from src.parsers.json_parser import HisJsonParser, InsuranceJsonParser
from src.parsers.excel_parser import HisExcelParser, InsuranceExcelParser
from src.parsers.factory import (
    ParserFactory,
    unified_parse,
    HisParser,
    InsuranceParser,
)

__all__ = [
    # 解析器类
    "HisCsvParser",
    "InsuranceCsvParser",
    "HisJsonParser",
    "InsuranceJsonParser",
    "HisExcelParser",
    "InsuranceExcelParser",
    # 工厂函数
    "ParserFactory",
    "unified_parse",
    "HisParser",
    "InsuranceParser",
]