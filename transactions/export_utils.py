"""
Utilities for exporting transaction ledgers and monthly payroll registers to Excel and CSV.
"""

import io
import csv
from decimal import Decimal
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from django.http import HttpResponse


def get_excel_styles():
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    
    sub_fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
    sub_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    
    total_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    total_font = Font(name="Calibri", size=11, bold=True, color="0F172A")
    
    border_side = Side(border_style="thin", color="CBD5E1")
    cell_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    
    return {
        'header_fill': header_fill,
        'header_font': header_font,
        'sub_fill': sub_fill,
        'sub_font': sub_font,
        'total_fill': total_fill,
        'total_font': total_font,
        'cell_border': cell_border,
    }


def autofit_columns(ws, max_len_cap=40):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), max_len_cap)


# ---------------------------------------------------------------------------
# 1. Transaction Ledger Exports
# ---------------------------------------------------------------------------

def export_transactions_csv(transactions):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="PayTrack_Transactions.csv"'
    
    # Write UTF-8 BOM so Excel opens special characters correctly
    response.write('\ufeff')
    writer = csv.writer(response)
    
    writer.writerow([
        'Transaction ID', 'Employee ID', 'Employee Name', 'Department',
        'Type', 'Amount (INR)', 'Payment Method', 'Status', 'Pay Period',
        'Transaction Date', 'Processed By', 'Description'
    ])
    
    for t in transactions:
        writer.writerow([
            t.transaction_id,
            t.employee.employee_id if t.employee else '',
            t.employee.full_name if t.employee else '',
            t.employee.department.name if (t.employee and t.employee.department) else 'Unassigned',
            t.get_transaction_type_display(),
            float(t.amount or 0),
            t.get_payment_method_display(),
            t.get_status_display(),
            t.pay_period,
            t.transaction_date.strftime('%Y-%m-%d') if t.transaction_date else '',
            t.processed_by.username if t.processed_by else '',
            t.description or ''
        ])
    return response


def export_transactions_excel(transactions):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.views.sheetView[0].showGridLines = True
    
    styles = get_excel_styles()
    
    headers = [
        'Transaction ID', 'Employee ID', 'Employee Name', 'Department',
        'Type', 'Amount (INR)', 'Payment Method', 'Status', 'Pay Period',
        'Transaction Date', 'Processed By', 'Description'
    ]
    
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = styles['header_fill']
        cell.font = styles['header_font']
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = styles['cell_border']
    
    for row_idx, t in enumerate(transactions, start=2):
        row = [
            t.transaction_id,
            t.employee.employee_id if t.employee else '',
            t.employee.full_name if t.employee else '',
            t.employee.department.name if (t.employee and t.employee.department) else 'Unassigned',
            t.get_transaction_type_display(),
            float(t.amount or 0),
            t.get_payment_method_display(),
            t.get_status_display(),
            t.pay_period,
            t.transaction_date.strftime('%Y-%m-%d') if t.transaction_date else '',
            t.processed_by.username if t.processed_by else '',
            t.description or ''
        ]
        ws.append(row)
        for col_idx in range(1, len(row) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = styles['cell_border']
            if col_idx == 6:  # Amount
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right")
    
    autofit_columns(ws)
    
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="PayTrack_Transactions.xlsx"'
    return response


# ---------------------------------------------------------------------------
# 2. Monthly Payroll Register Exports
# ---------------------------------------------------------------------------

def export_monthly_payroll_csv(pay_period, employee_rows):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="Payroll_Register_{pay_period}.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    
    writer.writerow([
        'Emp ID', 'Full Name', 'Department', 'Designation',
        'Basic (INR)', 'HRA (INR)', 'Conveyance (INR)', 'Medical (INR)', 'Special (INR)',
        'Gross Salary (INR)', 'PF (INR)', 'Professional Tax (INR)', 'TDS / Tax (INR)',
        'Total Deductions (INR)', 'Net Salary (INR)', 'Bank Name', 'Bank Account', 'IFSC Code', 'Status'
    ])
    
    for r in employee_rows:
        writer.writerow([
            r['employee_id'],
            r['full_name'],
            r['department'],
            r['designation'],
            float(r['basic']),
            float(r['hra']),
            float(r['conveyance']),
            float(r['medical']),
            float(r['special']),
            float(r['gross']),
            float(r['pf']),
            float(r['pt']),
            float(r['tds']),
            float(r['deductions']),
            float(r['net']),
            r['bank_name'],
            r['bank_account'],
            r['ifsc'],
            r['status']
        ])
    return response


def export_monthly_payroll_excel(pay_period, summary, dept_data, employee_rows):
    wb = openpyxl.Workbook()
    styles = get_excel_styles()
    
    # Sheet 1: Executive Summary
    ws_sum = wb.active
    ws_sum.title = "Summary & Departments"
    ws_sum.views.sheetView[0].showGridLines = True
    
    ws_sum.append(["PayTrack - Company Payroll Summary", ""])
    ws_sum.append([f"Pay Period: {pay_period}", ""])
    ws_sum.append([])
    
    ws_sum.merge_cells("A1:B1")
    ws_sum.cell(row=1, column=1).font = Font(name="Calibri", size=14, bold=True, color="1E293B")
    
    summary_headers = ["Metric", "Value"]
    ws_sum.append(summary_headers)
    for c in range(1, 3):
        cell = ws_sum.cell(row=4, column=c)
        cell.fill = styles['header_fill']
        cell.font = styles['header_font']
        cell.border = styles['cell_border']
        
    summary_metrics = [
        ("Total Headcount on Payroll", summary['total_headcount']),
        ("Total Gross Payroll (INR)", float(summary['total_gross'])),
        ("Total Allowances (INR)", float(summary['total_allowances'])),
        ("Total Deductions (PF + Taxes) (INR)", float(summary['total_deductions'])),
        ("Total Net Salary Disbursed (INR)", float(summary['total_net'])),
    ]
    for row_idx, (m, v) in enumerate(summary_metrics, start=5):
        ws_sum.append([m, v])
        ws_sum.cell(row=row_idx, column=1).border = styles['cell_border']
        c2 = ws_sum.cell(row=row_idx, column=2)
        c2.border = styles['cell_border']
        if isinstance(v, float):
            c2.number_format = '#,##0.00'
            c2.alignment = Alignment(horizontal="right")
            
    # Department breakdown table on Sheet 1
    start_dept_row = len(summary_metrics) + 7
    ws_sum.cell(row=start_dept_row - 1, column=1, value="Department Cost Allocation").font = Font(name="Calibri", size=12, bold=True, color="1E293B")
    
    dept_headers = ["Department", "Headcount", "Gross (INR)", "Deductions (INR)", "Net Payout (INR)"]
    ws_sum.append(dept_headers)
    for c in range(1, len(dept_headers) + 1):
        cell = ws_sum.cell(row=start_dept_row, column=c)
        cell.fill = styles['sub_fill']
        cell.font = styles['sub_font']
        cell.border = styles['cell_border']
        
    for r_idx, d in enumerate(dept_data, start=start_dept_row + 1):
        ws_sum.append([d['name'], d['count'], float(d['gross']), float(d['deductions']), float(d['net'])])
        for c in range(1, 6):
            cell = ws_sum.cell(row=r_idx, column=c)
            cell.border = styles['cell_border']
            if c >= 3:
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right")
    autofit_columns(ws_sum)

    # Sheet 2: Employee Payroll Register
    ws_emp = wb.create_sheet(title="Employee Register")
    ws_emp.views.sheetView[0].showGridLines = True
    
    emp_headers = [
        'Emp ID', 'Full Name', 'Department', 'Designation',
        'Basic (INR)', 'HRA (INR)', 'Conveyance (INR)', 'Medical (INR)', 'Special (INR)',
        'Gross Salary (INR)', 'PF (INR)', 'Professional Tax (INR)', 'TDS / Tax (INR)',
        'Total Deductions (INR)', 'Net Salary (INR)', 'Bank Name', 'Bank Account', 'IFSC Code', 'Status'
    ]
    ws_emp.append(emp_headers)
    for c in range(1, len(emp_headers) + 1):
        cell = ws_emp.cell(row=1, column=c)
        cell.fill = styles['header_fill']
        cell.font = styles['header_font']
        cell.border = styles['cell_border']
        cell.alignment = Alignment(horizontal="center", vertical="center")
        
    for r_idx, r in enumerate(employee_rows, start=2):
        row = [
            r['employee_id'], r['full_name'], r['department'], r['designation'],
            float(r['basic']), float(r['hra']), float(r['conveyance']), float(r['medical']), float(r['special']),
            float(r['gross']), float(r['pf']), float(r['pt']), float(r['tds']),
            float(r['deductions']), float(r['net']), r['bank_name'], r['bank_account'], r['ifsc'], r['status']
        ]
        ws_emp.append(row)
        for c in range(1, len(row) + 1):
            cell = ws_emp.cell(row=r_idx, column=c)
            cell.border = styles['cell_border']
            if 5 <= c <= 15:  # Currency columns
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right")
    autofit_columns(ws_emp)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="Payroll_Report_{pay_period}.xlsx"'
    return response
