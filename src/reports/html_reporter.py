"""
HTML 差异台账报表生成器
生成可排序/筛选的 HTML 报表，支持打印样式
"""
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.models import DiffReport, DiffType


# 差异类型中文映射
DIFF_TYPE_LABELS = {
    DiffType.UNMAPPABLE: "不可映射",
    DiffType.PRICE_LIMIT_DIFF: "限价差",
    DiffType.SPEC_DIFF: "规格差",
    DiffType.QTY_DIFF: "数量差",
    DiffType.MISSING: "缺失",
}

# 差异类型颜色（用于表格行高亮）
DIFF_TYPE_COLORS = {
    DiffType.UNMAPPABLE: "#ffcccc",
    DiffType.PRICE_LIMIT_DIFF: "#fff3cd",
    DiffType.SPEC_DIFF: "#d1ecf1",
    DiffType.QTY_DIFF: "#e2d9f3",
    DiffType.MISSING: "#f8d7da",
}


def generate_html_report(
    diff_report: DiffReport,
    output_path: str | Path,
    appeal_letter_path: Optional[str | Path] = None,
) -> None:
    """
    生成 HTML 差异台账报表

    Args:
        diff_report: 差异检测结果
        output_path: 输出 HTML 文件路径
        appeal_letter_path: 申诉材料文件路径（可选）
    """
    output_path = Path(output_path)
    html_content = _build_html(diff_report, appeal_letter_path)
    output_path.write_text(html_content, encoding="utf-8")


def _build_html(
    diff_report: DiffReport,
    appeal_letter_path: Optional[str | Path] = None,
) -> str:
    """构建完整 HTML 文档"""
    summary = diff_report.summary
    diff_list = diff_report.diff_list
    generated_at = diff_report.generated_at.strftime("%Y-%m-%d %H:%M:%S")

    # 摘要区 HTML
    summary_html = _build_summary_section(summary)

    # 明细表 HTML
    diff_table_html = _build_diff_table(diff_list)

    # 申诉材料下载链接
    appeal_link_html = ""
    if appeal_letter_path:
        appeal_link_html = f'''
        <div class="appeal-section">
            <a href="{Path(appeal_letter_path).name}" class="btn-download" download>下载申诉材料草稿</a>
        </div>
        '''

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医保结算差异台账</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Microsoft YaHei", sans-serif;
            padding: 20px;
            background: #f5f5f5;
            color: #333;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
            color: white;
            padding: 24px 30px;
        }}
        .header h1 {{
            font-size: 24px;
            margin-bottom: 8px;
        }}
        .header .timestamp {{
            font-size: 14px;
            opacity: 0.9;
        }}
        .summary-section {{
            padding: 24px 30px;
            border-bottom: 1px solid #eee;
        }}
        .summary-section h2 {{
            font-size: 16px;
            color: #666;
            margin-bottom: 16px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .summary-cards {{
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
        }}
        .summary-card {{
            flex: 1;
            min-width: 120px;
            padding: 16px;
            border-radius: 8px;
            text-align: center;
        }}
        .summary-card.total {{ background: #e0e7ff; }}
        .summary-card.unmappable {{ background: #ffcccc; }}
        .summary-card.price-limit {{ background: #fff3cd; }}
        .summary-card.spec {{ background: #d1ecf1; }}
        .summary-card.qty {{ background: #e2d9f3; }}
        .summary-card.missing {{ background: #f8d7da; }}
        .summary-card .number {{
            font-size: 32px;
            font-weight: bold;
            margin-bottom: 4px;
        }}
        .summary-card .label {{
            font-size: 13px;
            color: #555;
        }}
        .table-section {{
            padding: 24px 30px;
        }}
        .table-section h2 {{
            font-size: 16px;
            color: #666;
            margin-bottom: 16px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .table-controls {{
            margin-bottom: 16px;
            display: flex;
            gap: 12px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .table-controls input[type="text"] {{
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
            width: 250px;
        }}
        .table-controls select {{
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
        }}
        .table-controls .btn-clear {{
            padding: 8px 16px;
            background: #6c757d;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
        }}
        .table-wrapper {{
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}
        th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #333;
            cursor: pointer;
            user-select: none;
            white-space: nowrap;
        }}
        th:hover {{
            background: #e9ecef;
        }}
        th .sort-icon {{
            margin-left: 4px;
            opacity: 0.5;
        }}
        th.sorted .sort-icon {{
            opacity: 1;
        }}
        tbody tr:hover {{
            background: #f8f9fa;
        }}
        .diff-type-cell {{
            font-weight: 600;
            white-space: nowrap;
        }}
        .diff-type-不可映射 {{ background: #ffcccc; }}
        .diff-type-限价差 {{ background: #fff3cd; }}
        .diff-type-规格差 {{ background: #d1ecf1; }}
        .diff-type-数量差 {{ background: #e2d9f3; }}
        .diff-type-缺失 {{ background: #f8d7da; }}
        .suggestion-cell {{
            max-width: 300px;
            color: #666;
            font-size: 13px;
        }}
        .appeal-section {{
            padding: 24px 30px;
            border-top: 1px solid #eee;
        }}
        .btn-download {{
            display: inline-block;
            padding: 12px 24px;
            background: #2563eb;
            color: white;
            text-decoration: none;
            border-radius: 4px;
            font-size: 14px;
        }}
        .btn-download:hover {{
            background: #1e40af;
        }}
        .no-data {{
            text-align: center;
            padding: 48px;
            color: #666;
        }}
        .footer {{
            padding: 16px 30px;
            background: #f8f9fa;
            text-align: center;
            color: #999;
            font-size: 12px;
        }}
        /* 打印样式 */
        @media print {{
            body {{
                background: white;
                padding: 0;
            }}
            .container {{
                box-shadow: none;
            }}
            .table-controls {{
                display: none;
            }}
            .btn-download {{
                display: none;
            }}
            .header {{
                background: #1e40af !important;
                -webkit-print-color-adjust: exact;
                print-color-adjust: exact;
            }}
            th {{
                background: #e9ecef !important;
                -webkit-print-color-adjust: exact;
                print-color-adjust: exact;
            }}
            .diff-type-不可映射 {{ background: #ffcccc !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
            .diff-type-限价差 {{ background: #fff3cd !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
            .diff-type-规格差 {{ background: #d1ecf1 !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
            .diff-type-数量差 {{ background: #e2d9f3 !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
            .diff-type-缺失 {{ background: #f8d7da !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>医保结算差异台账</h1>
            <div class="timestamp">生成时间：{generated_at}</div>
        </div>

        <div class="summary-section">
            <h2>汇总统计</h2>
            <div class="summary-cards">
                <div class="summary-card total">
                    <div class="number">{summary.total}</div>
                    <div class="label">差异总数</div>
                </div>
                <div class="summary-card unmappable">
                    <div class="number">{summary.unmappable}</div>
                    <div class="label">不可映射</div>
                </div>
                <div class="summary-card price-limit">
                    <div class="number">{summary.price_limit_diff}</div>
                    <div class="label">限价差</div>
                </div>
                <div class="summary-card spec">
                    <div class="number">{summary.spec_diff}</div>
                    <div class="label">规格差</div>
                </div>
                <div class="summary-card qty">
                    <div class="number">{summary.qty_diff}</div>
                    <div class="label">数量差</div>
                </div>
                <div class="summary-card missing">
                    <div class="number">{summary.missing}</div>
                    <div class="label">缺失</div>
                </div>
            </div>
        </div>

        <div class="table-section">
            <h2>差异明细</h2>
            <div class="table-controls">
                <input type="text" id="searchInput" placeholder="搜索项目名称、建议...">
                <select id="typeFilter">
                    <option value="">全部类型</option>
                    <option value="不可映射">不可映射</option>
                    <option value="限价差">限价差</option>
                    <option value="规格差">规格差</option>
                    <option value="数量差">数量差</option>
                    <option value="缺失">缺失</option>
                </select>
                <button class="btn-clear" onclick="clearFilters()">清除筛选</button>
            </div>
            <div class="table-wrapper">
                <table id="diffTable">
                    <thead>
                        <tr>
                            <th onclick="sortTable(0)">序号 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(1)">差异类型 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(2)">HIS项目 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(3)">医保项目 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(4)">HIS值 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(5)">医保值 <span class="sort-icon">↕</span></th>
                            <th onclick="sortTable(6)">建议 <span class="sort-icon">↕</span></th>
                        </tr>
                    </thead>
                    <tbody>
                        {diff_table_html}
                    </tbody>
                </table>
            </div>
        </div>

        {appeal_link_html}

        <div class="footer">
            医保结算差异枚举台账系统 | 仅供内部使用
        </div>
    </div>

    <script>
        // 搜索过滤
        document.getElementById('searchInput').addEventListener('input', function() {{
            filterTable();
        }});

        document.getElementById('typeFilter').addEventListener('change', function() {{
            filterTable();
        }});

        function filterTable() {{
            const searchText = document.getElementById('searchInput').value.toLowerCase();
            const typeFilter = document.getElementById('typeFilter').value;
            const rows = document.getElementById('diffTable').getElementsByTagName('tbody')[0].getElementsByTagName('tr');

            for (let row of rows) {{
                const cells = row.getElementsByTagName('td');
                const text = Array.from(cells).map(c => c.textContent.toLowerCase()).join(' ');
                const type = cells[1] ? cells[1].textContent : '';

                const matchesSearch = text.includes(searchText);
                const matchesType = typeFilter === '' || type.includes(typeFilter);

                row.style.display = matchesSearch && matchesType ? '' : 'none';
            }}
        }}

        function clearFilters() {{
            document.getElementById('searchInput').value = '';
            document.getElementById('typeFilter').value = '';
            filterTable();
        }}

        // 排序
        let sortDirection = {{}};
        function sortTable(colIndex) {{
            const table = document.getElementById('diffTable');
            const tbody = table.getElementsByTagName('tbody')[0];
            const rows = Array.from(tbody.getElementsByTagName('tr'));

            const direction = sortDirection[colIndex] = !sortDirection[colIndex];

            rows.sort(function(a, b) {{
                const aText = a.getElementsByTagName('td')[colIndex].textContent.trim();
                const bText = b.getElementsByTagName('td')[colIndex].textContent.trim();

                // 尝试数字排序
                const aNum = parseFloat(aText);
                const bNum = parseFloat(bText);
                if (!isNaN(aNum) && !isNaN(bNum)) {{
                    return direction ? aNum - bNum : bNum - aNum;
                }}

                // 字符串排序
                return direction ? aText.localeCompare(bText) : bText.localeCompare(aText);
            }});

            // 重新插入行
            for (let row of rows) {{
                tbody.appendChild(row);
            }}

            // 更新排序图标
            const headers = table.getElementsByTagName('th');
            for (let i = 0; i < headers.length; i++) {{
                if (i === colIndex) {{
                    headers[i].classList.add('sorted');
                }} else {{
                    headers[i].classList.remove('sorted');
                }}
            }}
        }}
    </script>
</body>
</html>'''
    return html


def _build_diff_table(diff_list: list) -> str:
    """构建差异明细表 HTML"""
    if not diff_list:
        return '<tr><td colspan="7" class="no-data">未检测到差异</td></tr>'

    rows = []
    for idx, diff in enumerate(diff_list, start=1):
        diff_type_label = DIFF_TYPE_LABELS.get(diff.diff_type, str(diff.diff_type))
        css_class = f"diff-type-{diff_type_label}"

        # 从 his_value 和 insurance_value 提取得用于显示的内容
        his_display = diff.his_value if diff.his_value else "（无记录）"
        ins_display = diff.insurance_value if diff.insurance_value else "（无记录）"

        row = f'''        <tr>
            <td>{idx}</td>
            <td class="diff-type-cell {css_class}">{diff_type_label}</td>
            <td>{his_display}</td>
            <td>{ins_display}</td>
            <td>{diff.his_value}</td>
            <td>{diff.insurance_value}</td>
            <td class="suggestion-cell">{diff.suggestion}</td>
        </tr>'''
        rows.append(row)

    return '\n'.join(rows)


def _build_summary_section(summary) -> str:
    """构建摘要区 HTML"""
    # 此处摘要已在内嵌 HTML 中直接使用 summary 对象属性
    # 返回空字符串，因为摘要直接在 HTML 中构建
    return ""