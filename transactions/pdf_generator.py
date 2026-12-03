"""
PDF generator for employee salary payslips using ReportLab.
"""

import io
from decimal import Decimal
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch


def generate_payslip_pdf(payslip):
    """
    Generates a PDF bytes buffer for the given Payslip model instance.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#1e293b'),
        alignment=1,  # Center
        fontName='Helvetica-Bold',
    )
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor('#64748b'),
        alignment=1,
    )
    section_title = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor('#1e293b'),
        fontName='Helvetica-Bold',
    )
    cell_label = ParagraphStyle(
        'CellLabel',
        parent=styles['Normal'],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#64748b'),
    )
    cell_value = ParagraphStyle(
        'CellValue',
        parent=styles['Normal'],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#0f172a'),
        fontName='Helvetica-Bold',
    )
    table_cell = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#1e293b'),
    )
    table_num = ParagraphStyle(
        'TableNum',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#1e293b'),
        alignment=2,  # Right
    )
    table_num_bold = ParagraphStyle(
        'TableNumBold',
        parent=table_num,
        fontName='Helvetica-Bold',
    )

    story = []

    # 1. Header
    story.append(Paragraph("PAYTRACK", title_style))
    story.append(Paragraph("Employee Payment & Payroll Platform", subtitle_style))
    story.append(Spacer(1, 4))
    period_text = f"SALARY PAYSLIP &ndash; {payslip.pay_period.upper()}"
    story.append(Paragraph(f"<b>{period_text}</b>", ParagraphStyle('Period', parent=subtitle_style, textColor=colors.HexColor('#2563eb'), fontSize=12)))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563eb'), spaceBefore=2, spaceAfter=10))

    # 2. Meta Info (Payslip No & Payment Date)
    meta_data = [
        [
            Paragraph("<b>Payslip Number:</b>", cell_label),
            Paragraph(payslip.payslip_number, cell_value),
            Paragraph("<b>Payment Date:</b>", cell_label),
            Paragraph(payslip.payment_date.strftime("%B %d, %Y"), cell_value),
        ],
        [
            Paragraph("<b>Status:</b>", cell_label),
            Paragraph(payslip.get_payment_status_display(), cell_value),
            Paragraph("<b>Payment Method:</b>", cell_label),
            Paragraph(payslip.get_payment_method_display(), cell_value),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[100, 170, 100, 170])
    meta_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # 3. Employee Info Block
    emp = payslip.employee
    emp_data = [
        [
            Paragraph("Employee Name", cell_label),
            Paragraph(emp.full_name, cell_value),
            Paragraph("Employee ID", cell_label),
            Paragraph(emp.employee_id, cell_value),
        ],
        [
            Paragraph("Department", cell_label),
            Paragraph(str(emp.department or '—'), cell_value),
            Paragraph("Designation", cell_label),
            Paragraph(emp.designation or '—', cell_value),
        ],
        [
            Paragraph("Bank Name", cell_label),
            Paragraph(emp.bank_name or '—', cell_value),
            Paragraph("Bank Account", cell_label),
            Paragraph(emp.bank_account_number or '—', cell_value),
        ],
        [
            Paragraph("IFSC / Code", cell_label),
            Paragraph(emp.ifsc_code or '—', cell_value),
            Paragraph("Joining Date", cell_label),
            Paragraph(emp.hire_date.strftime("%b %d, %Y") if emp.hire_date else '—', cell_value),
        ]
    ]
    emp_table = Table(emp_data, colWidths=[100, 170, 100, 170])
    emp_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(emp_table)
    story.append(Spacer(1, 14))

    # 4. Salary Breakdown Table (Earnings vs Deductions)
    fmt = lambda val: f"{Decimal(str(val or 0)):,.2f}"

    earnings = [
        ("Basic Salary", fmt(payslip.basic_salary)),
        ("House Rent Allowance (HRA)", fmt(payslip.hra)),
        ("Conveyance Allowance", fmt(payslip.conveyance_allowance)),
        ("Medical Allowance", fmt(payslip.medical_allowance)),
        ("Special Allowance", fmt(payslip.special_allowance)),
    ]

    deductions = [
        ("Provident Fund (PF)", fmt(payslip.provident_fund)),
        ("Professional Tax", fmt(payslip.professional_tax)),
        ("Income Tax (TDS)", fmt(payslip.income_tax)),
        ("Other Deductions", fmt(payslip.other_deductions)),
        ("", ""),
    ]

    breakdown_data = [
        [
            Paragraph("<b>EARNINGS</b>", section_title),
            Paragraph("<b>AMOUNT (INR)</b>", ParagraphStyle('RHead', parent=section_title, alignment=2)),
            Paragraph("<b>DEDUCTIONS</b>", section_title),
            Paragraph("<b>AMOUNT (INR)</b>", ParagraphStyle('RHead2', parent=section_title, alignment=2)),
        ]
    ]

    for (e_name, e_amt), (d_name, d_amt) in zip(earnings, deductions):
        breakdown_data.append([
            Paragraph(e_name, table_cell),
            Paragraph(e_amt, table_num) if e_amt else Paragraph("", table_cell),
            Paragraph(d_name, table_cell),
            Paragraph(d_amt, table_num) if d_amt else Paragraph("", table_cell),
        ])

    # Totals row
    breakdown_data.append([
        Paragraph("<b>Total Earnings (Gross)</b>", ParagraphStyle('B1', parent=table_cell, fontName='Helvetica-Bold')),
        Paragraph(f"<b>{fmt(payslip.gross_salary)}</b>", table_num_bold),
        Paragraph("<b>Total Deductions</b>", ParagraphStyle('B2', parent=table_cell, fontName='Helvetica-Bold')),
        Paragraph(f"<b>{fmt(payslip.total_deductions)}</b>", table_num_bold),
    ])

    breakdown_table = Table(breakdown_data, colWidths=[180, 90, 180, 90])
    breakdown_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#e0f2fe')),
        ('BACKGROUND', (2, 0), (3, 0), colors.HexColor('#fee2e2')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#94a3b8')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor('#64748b')),
        ('LINEABOVE', (0, -1), (-1, -1), 1, colors.HexColor('#64748b')),
        ('BACKGROUND', (0, -1), (1, -1), colors.HexColor('#f0f9ff')),
        ('BACKGROUND', (2, -1), (3, -1), colors.HexColor('#fff1f2')),
    ]))
    story.append(breakdown_table)
    story.append(Spacer(1, 12))

    # 5. Net Salary Highlight Card
    net_data = [
        [
            Paragraph("<b>NET SALARY PAYABLE:</b>", ParagraphStyle('NetLabel', parent=styles['Normal'], fontSize=12, fontName='Helvetica-Bold', textColor=colors.HexColor('#065f46'))),
            Paragraph(f"<b>INR {fmt(payslip.net_salary)}</b>", ParagraphStyle('NetVal', parent=styles['Normal'], fontSize=14, fontName='Helvetica-Bold', alignment=2, textColor=colors.HexColor('#065f46'))),
        ]
    ]
    net_table = Table(net_data, colWidths=[300, 240])
    net_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#dcfce7')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#16a34a')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(net_table)
    story.append(Spacer(1, 25))

    # 6. Signatures and Note
    sig_data = [
        [
            Paragraph("<i>This is a computer-generated payslip and does not require a physical signature.</i>", ParagraphStyle('Foot', parent=styles['Normal'], fontSize=8, textColor=colors.HexColor('#94a3b8'))),
            Paragraph("<b>Authorized Signatory</b><br/><br/>PayTrack HR / Finance", ParagraphStyle('Sig', parent=styles['Normal'], fontSize=9, alignment=2, textColor=colors.HexColor('#475569'))),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[340, 200])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story.append(sig_table)

    doc.build(story)
    buffer.seek(0)
    return buffer


def generate_monthly_payroll_report_pdf(pay_period, summary, dept_data, employee_data):
    """
    Generates a landscape executive Company Payroll Summary Report PDF.
    """
    import datetime
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        rightMargin=30,
        leftMargin=30,
        topMargin=25,
        bottomMargin=25,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'RepTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#1e293b'),
        alignment=0,
        fontName='Helvetica-Bold',
    )
    sub_style = ParagraphStyle(
        'RepSub',
        parent=styles['Normal'],
        fontSize=10,
        leading=13,
        textColor=colors.HexColor('#64748b'),
    )
    th_style = ParagraphStyle(
        'TH',
        parent=styles['Normal'],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#ffffff'),
        fontName='Helvetica-Bold',
    )
    th_num = ParagraphStyle('THNum', parent=th_style, alignment=2)
    td_style = ParagraphStyle(
        'TD',
        parent=styles['Normal'],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#1e293b'),
    )
    td_num = ParagraphStyle('TDNum', parent=td_style, alignment=2)
    td_bold_num = ParagraphStyle('TDBoldNum', parent=td_num, fontName='Helvetica-Bold')

    fmt = lambda v: f"{Decimal(str(v or 0)):,.2f}"

    story = []

    # 1. Header
    now_str = datetime.date.today().strftime('%B %d, %Y')
    header_data = [
        [
            Paragraph("<b>PayTrack</b> &ndash; Company Payroll Summary Report", title_style),
            Paragraph(f"<b>Pay Period:</b> {pay_period}<br/><b>Generated:</b> {now_str}", ParagraphStyle('HeadR', parent=sub_style, alignment=2)),
        ]
    ]
    header_table = Table(header_data, colWidths=[500, 230])
    header_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563eb'), spaceBefore=4, spaceAfter=8))

    # 2. Executive KPI Box
    kpi_data = [
        [
            Paragraph("Total Employees", ParagraphStyle('K1', parent=sub_style, fontSize=8)),
            Paragraph("Gross Payroll", ParagraphStyle('K2', parent=sub_style, fontSize=8)),
            Paragraph("Total Allowances", ParagraphStyle('K3', parent=sub_style, fontSize=8)),
            Paragraph("Total Deductions", ParagraphStyle('K4', parent=sub_style, fontSize=8)),
            Paragraph("Net Disbursed", ParagraphStyle('K5', parent=sub_style, fontSize=8, fontName='Helvetica-Bold', textColor=colors.HexColor('#16a34a'))),
        ],
        [
            Paragraph(f"<b>{summary['total_headcount']}</b>", ParagraphStyle('KV1', parent=title_style, fontSize=13)),
            Paragraph(f"<b>INR {fmt(summary['total_gross'])}</b>", ParagraphStyle('KV2', parent=title_style, fontSize=13)),
            Paragraph(f"<b>INR {fmt(summary['total_allowances'])}</b>", ParagraphStyle('KV3', parent=title_style, fontSize=13)),
            Paragraph(f"<b>INR {fmt(summary['total_deductions'])}</b>", ParagraphStyle('KV4', parent=title_style, fontSize=13, textColor=colors.HexColor('#dc2626'))),
            Paragraph(f"<b>INR {fmt(summary['total_net'])}</b>", ParagraphStyle('KV5', parent=title_style, fontSize=14, textColor=colors.HexColor('#16a34a'))),
        ]
    ]
    kpi_table = Table(kpi_data, colWidths=[110, 155, 155, 155, 155])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # 3. Department Breakdown Table
    story.append(Paragraph("<b>Department-wise Cost Breakdown</b>", ParagraphStyle('Sec1', parent=styles['Normal'], fontSize=10, fontName='Helvetica-Bold', textColor=colors.HexColor('#1e293b'))))
    story.append(Spacer(1, 3))
    dept_rows = [
        [
            Paragraph("Department", th_style),
            Paragraph("Headcount", th_num),
            Paragraph("Gross (INR)", th_num),
            Paragraph("Deductions (INR)", th_num),
            Paragraph("Net Payout (INR)", th_num),
        ]
    ]
    for d in dept_data:
        dept_rows.append([
            Paragraph(d['name'], td_style),
            Paragraph(str(d['count']), td_num),
            Paragraph(fmt(d['gross']), td_num),
            Paragraph(fmt(d['deductions']), td_num),
            Paragraph(fmt(d['net']), td_bold_num),
        ])
    dept_table = Table(dept_rows, colWidths=[230, 100, 130, 130, 140])
    dept_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334155')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#94a3b8')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(dept_table)
    story.append(Spacer(1, 8))

    # 4. Itemized Employee Register Table
    story.append(Paragraph("<b>Employee Payroll Register</b>", ParagraphStyle('Sec2', parent=styles['Normal'], fontSize=10, fontName='Helvetica-Bold', textColor=colors.HexColor('#1e293b'))))
    story.append(Spacer(1, 3))
    emp_rows = [
        [
            Paragraph("Emp ID", th_style),
            Paragraph("Employee Name", th_style),
            Paragraph("Department", th_style),
            Paragraph("Basic", th_num),
            Paragraph("HRA", th_num),
            Paragraph("Gross", th_num),
            Paragraph("PF", th_num),
            Paragraph("Tax/TDS", th_num),
            Paragraph("Total Ded.", th_num),
            Paragraph("Net Pay (INR)", th_num),
            Paragraph("Status", th_style),
        ]
    ]
    for e in employee_data:
        emp_rows.append([
            Paragraph(e['employee_id'], td_style),
            Paragraph(e['full_name'], td_style),
            Paragraph(e['department'], td_style),
            Paragraph(fmt(e['basic']), td_num),
            Paragraph(fmt(e['hra']), td_num),
            Paragraph(fmt(e['gross']), td_num),
            Paragraph(fmt(e['pf']), td_num),
            Paragraph(fmt(e['tds']), td_num),
            Paragraph(fmt(e['deductions']), td_num),
            Paragraph(fmt(e['net']), td_bold_num),
            Paragraph(e['status'], td_style),
        ])
    emp_table = Table(emp_rows, colWidths=[55, 110, 85, 60, 55, 65, 50, 50, 60, 80, 60])
    emp_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#94a3b8')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(emp_table)
    story.append(Spacer(1, 10))

    # 5. Sign-off Footer
    foot_data = [
        [
            Paragraph("<i>Generated securely by PayTrack Platform &bull; Confidential Internal Report</i>", ParagraphStyle('F1', parent=sub_style, fontSize=7.5)),
            Paragraph("<b>Authorized Finance & Payroll Approval:</b> ___________________________", ParagraphStyle('F2', parent=sub_style, fontSize=7.5, alignment=2)),
        ]
    ]
    foot_table = Table(foot_data, colWidths=[400, 330])
    story.append(foot_table)

    doc.build(story)
    buffer.seek(0)
    return buffer
