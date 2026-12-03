"""
Views for the Employee Payment Transaction platform.

Access control:
- Staff/admin users (is_staff=True) see all company data and can manage everything.
- Normal users only see their own employee profile and their own payment transactions.
"""

from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Sum, Count, Q
from django.db.models.functions import TruncMonth
from django.http import JsonResponse, HttpResponse
from django.core.exceptions import PermissionDenied

from .models import Department, Employee, PayrollTransaction, TransactionAudit, Payslip
from .forms import (
    DepartmentForm,
    EmployeeForm,
    PayrollTransactionForm,
    TransactionStatusForm,
    SignUpForm,
    PayslipGenerateForm,
)
from .pdf_generator import generate_payslip_pdf, generate_monthly_payroll_report_pdf
from .export_utils import (
    export_transactions_csv,
    export_transactions_excel,
    export_monthly_payroll_csv,
    export_monthly_payroll_excel,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def is_admin(user):
    """Return True if the user is staff/admin."""
    return user.is_authenticated and user.is_staff


def get_employee_for_user(user):
    """Return the Employee linked to this user, or None."""
    try:
        return user.employee
    except Employee.DoesNotExist:
        return None


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_staff = False  # normal user, not admin
            user.save()

            # Try to link to an existing Employee record by email
            try:
                emp = Employee.objects.get(email=user.email)
                emp.user = user
                emp.save()
            except Employee.DoesNotExist:
                pass

            messages.success(request, 'Account created. Please log in.')
            return redirect('login')
    else:
        form = SignUpForm()
    return render(request, 'registration/signup.html', {'form': form})


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    if is_admin(request.user):
        return _admin_dashboard(request)
    return _user_dashboard(request)


def _admin_dashboard(request):
    """Company-wide dashboard for admins."""
    import datetime
    now = datetime.date.today()
    current_month_str = now.strftime('%Y-%m')
    current_month_name = now.strftime('%B %Y')

    total_employees = Employee.objects.count()
    active_employees = Employee.objects.filter(
        employment_status=Employee.EmploymentStatus.ACTIVE
    ).count()
    total_departments = Department.objects.count()
    total_transactions = PayrollTransaction.objects.count()

    pending_txns = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.PENDING
    ).count()
    paid_txns = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.PAID
    ).count()
    failed_txns = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.REJECTED
    ).count()

    total_paid_amount = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.PAID
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    # Current month payroll calculation
    current_month_payroll = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.PAID,
        pay_period=current_month_str
    ).aggregate(total=Sum('amount'))['total']
    if current_month_payroll is None:
        current_month_payroll = PayrollTransaction.objects.filter(
            status=PayrollTransaction.PaymentStatus.PAID,
            transaction_date__year=now.year,
            transaction_date__month=now.month
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    failed_amount = PayrollTransaction.objects.filter(
        status=PayrollTransaction.PaymentStatus.REJECTED
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    recent_txns = PayrollTransaction.objects.select_related('employee', 'employee__department')[:10]

    monthly = (
        PayrollTransaction.objects
        .filter(status=PayrollTransaction.PaymentStatus.PAID)
        .annotate(month=TruncMonth('transaction_date'))
        .values('month')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )

    by_type = (
        PayrollTransaction.objects
        .values('transaction_type')
        .annotate(count=Count('id'), total=Sum('amount'))
    )

    by_dept = (
        PayrollTransaction.objects
        .select_related('employee__department')
        .values('employee__department__name')
        .annotate(count=Count('id'), total=Sum('amount'))
    )

    context = {
        'is_admin': True,
        'total_employees': total_employees,
        'active_employees': active_employees,
        'total_departments': total_departments,
        'total_transactions': total_transactions,
        'pending_txns': pending_txns,
        'paid_txns': paid_txns,
        'failed_txns': failed_txns,
        'failed_amount': failed_amount,
        'total_paid_amount': total_paid_amount,
        'current_month_payroll': current_month_payroll,
        'current_month_name': current_month_name,
        'recent_txns': recent_txns,
        'monthly': monthly,
        'by_type': by_type,
        'by_dept': by_dept,
    }
    return render(request, 'transactions/dashboard.html', context)


def _user_dashboard(request):
    """Personal dashboard for a normal user — shows only their own data."""
    employee = get_employee_for_user(request.user)

    if not employee:
        context = {
            'is_admin': False,
            'no_profile': True,
        }
        return render(request, 'transactions/dashboard.html', context)

    txns = employee.transactions.all()
    total_received = txns.filter(
        status=PayrollTransaction.PaymentStatus.PAID
    ).aggregate(total=Sum('amount'))['total'] or 0

    pending_count = txns.filter(
        status=PayrollTransaction.PaymentStatus.PENDING
    ).count()

    paid_count = txns.filter(
        status=PayrollTransaction.PaymentStatus.PAID
    ).count()

    # Monthly personal payout
    monthly = (
        txns.filter(status=PayrollTransaction.PaymentStatus.PAID)
        .annotate(month=TruncMonth('transaction_date'))
        .values('month')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )

    # By type
    by_type = (
        txns.values('transaction_type')
        .annotate(count=Count('id'), total=Sum('amount'))
    )

    # By status
    by_status = txns.values('status').annotate(count=Count('id'))

    context = {
        'is_admin': False,
        'employee': employee,
        'txns': txns[:10],
        'total_received': total_received,
        'pending_count': pending_count,
        'paid_count': paid_count,
        'total_txns': txns.count(),
        'monthly': monthly,
        'by_type': by_type,
        'by_status': by_status,
    }
    return render(request, 'transactions/dashboard.html', context)


# ---------------------------------------------------------------------------
# Department views (admin only)
# ---------------------------------------------------------------------------

@login_required
def department_list(request):
    if not is_admin(request.user):
        raise PermissionDenied
    departments = Department.objects.annotate(employee_count=Count('employees'))
    return render(request, 'transactions/department_list.html', {'departments': departments})


@login_required
def department_create(request):
    if not is_admin(request.user):
        raise PermissionDenied
    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Department created successfully.')
            return redirect('department_list')
    else:
        form = DepartmentForm()
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Create Department'})


@login_required
def department_update(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            form.save()
            messages.success(request, 'Department updated successfully.')
            return redirect('department_list')
    else:
        form = DepartmentForm(instance=department)
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Edit Department'})


@login_required
def department_delete(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        department.delete()
        messages.success(request, 'Department deleted.')
        return redirect('department_list')
    return render(request, 'transactions/confirm_delete.html', {'object': department, 'type': 'department'})


# ---------------------------------------------------------------------------
# Employee views
# ---------------------------------------------------------------------------

@login_required
def employee_list(request):
    if not is_admin(request.user):
        # Normal user: redirect to their own profile
        employee = get_employee_for_user(request.user)
        if employee:
            return redirect('employee_detail', pk=employee.pk)
        messages.error(request, 'No employee profile linked to your account.')
        return redirect('dashboard')

    employees = Employee.objects.select_related('department').all()
    return render(request, 'transactions/employee_list.html', {'employees': employees})


@login_required
def employee_detail(request, pk):
    employee = get_object_or_404(Employee, pk=pk)

    # Normal users can only view their own profile
    if not is_admin(request.user):
        user_emp = get_employee_for_user(request.user)
        if not user_emp or user_emp.pk != employee.pk:
            raise PermissionDenied

    txns = employee.transactions.all()
    total_paid = txns.filter(status=PayrollTransaction.PaymentStatus.PAID).aggregate(
        total=Sum('amount')
    )['total'] or 0
    return render(request, 'transactions/employee_detail.html', {
        'employee': employee, 'txns': txns, 'total_paid': total_paid,
        'is_admin': is_admin(request.user),
    })


@login_required
def employee_create(request):
    if not is_admin(request.user):
        raise PermissionDenied
    if request.method == 'POST':
        form = EmployeeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Employee created successfully.')
            return redirect('employee_list')
    else:
        form = EmployeeForm()
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Create Employee'})


@login_required
def employee_update(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        form = EmployeeForm(request.POST, instance=employee)
        if form.is_valid():
            form.save()
            messages.success(request, 'Employee updated successfully.')
            return redirect('employee_list')
    else:
        form = EmployeeForm(instance=employee)
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Edit Employee'})


@login_required
def employee_delete(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        employee.delete()
        messages.success(request, 'Employee deleted.')
        return redirect('employee_list')
    return render(request, 'transactions/confirm_delete.html', {'object': employee, 'type': 'employee'})


@login_required
def employee_toggle_status(request, pk):
    """Deactivate or reactivate an employee safely without wiping out historical payroll data."""
    if not is_admin(request.user):
        raise PermissionDenied
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'reactivate':
            employee.employment_status = Employee.EmploymentStatus.ACTIVE
            employee.save()
            messages.success(request, f'Employee {employee.full_name} has been reactivated to Active status.')
        else:
            employee.employment_status = Employee.EmploymentStatus.TERMINATED
            employee.save()
            messages.warning(
                request,
                f'Employee {employee.full_name} has been deactivated (status set to Terminated). Historical payroll records preserved.'
            )
    return redirect('employee_detail', pk=employee.pk)


# ---------------------------------------------------------------------------
# Transaction views
# ---------------------------------------------------------------------------

@login_required
def transaction_list(request):
    txns = PayrollTransaction.objects.select_related('employee', 'employee__department', 'processed_by')

    # Normal users only see their own transactions
    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee:
            messages.error(request, 'No employee profile linked to your account.')
            return redirect('dashboard')
        txns = txns.filter(employee=employee)

    # Filters
    status = request.GET.get('status')
    txn_type = request.GET.get('type')
    employee_q = request.GET.get('q')

    if status:
        txns = txns.filter(status=status)
    if txn_type:
        txns = txns.filter(transaction_type=txn_type)
    if employee_q and is_admin(request.user):
        txns = txns.filter(
            Q(employee__first_name__icontains=employee_q) |
            Q(employee__last_name__icontains=employee_q) |
            Q(employee__employee_id__icontains=employee_q)
        )

    return render(request, 'transactions/transaction_list.html', {
        'txns': txns,
        'status_choices': PayrollTransaction.PaymentStatus.choices,
        'type_choices': PayrollTransaction.TransactionType.choices,
        'selected_status': status or '',
        'selected_type': txn_type or '',
        'search_q': employee_q or '',
        'is_admin': is_admin(request.user),
    })


@login_required
def transaction_detail(request, pk):
    txn = get_object_or_404(PayrollTransaction, pk=pk)

    # Normal users can only view their own transactions
    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee or txn.employee_id != employee.pk:
            raise PermissionDenied

    audits = txn.audits.all()

    if request.method == 'POST':
        # Only admins can update transaction status
        if not is_admin(request.user):
            raise PermissionDenied

        status_form = TransactionStatusForm(request.POST)
        if status_form.is_valid():
            new_status = status_form.cleaned_data['new_status']
            old_status = txn.status

            if new_status != old_status:
                txn.status = new_status
                txn.processed_by = request.user
                txn.save()

                TransactionAudit.objects.create(
                    transaction=txn,
                    previous_status=old_status,
                    new_status=new_status,
                    changed_by=request.user,
                    remark=status_form.cleaned_data.get('remark', ''),
                )
                messages.success(request, f'Transaction status updated to {new_status}.')
            return redirect('transaction_detail', pk=txn.pk)
    else:
        status_form = TransactionStatusForm()

    return render(request, 'transactions/transaction_detail.html', {
        'txn': txn, 'audits': audits, 'status_form': status_form,
        'is_admin': is_admin(request.user),
    })


@login_required
def transaction_create(request):
    if not is_admin(request.user):
        raise PermissionDenied
    if request.method == 'POST':
        form = PayrollTransactionForm(request.POST)
        if form.is_valid():
            txn = form.save(commit=False)
            txn.processed_by = request.user
            txn.save()
            TransactionAudit.objects.create(
                transaction=txn,
                previous_status='',
                new_status=txn.status,
                changed_by=request.user,
                remark='Transaction created',
            )
            messages.success(request, 'Transaction created successfully.')
            return redirect('transaction_list')
    else:
        form = PayrollTransactionForm()
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Create Transaction'})


@login_required
def transaction_update(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    txn = get_object_or_404(PayrollTransaction, pk=pk)
    if txn.status != PayrollTransaction.PaymentStatus.PENDING:
        messages.error(request, 'Only pending transactions can be edited.')
        return redirect('transaction_detail', pk=txn.pk)

    if request.method == 'POST':
        form = PayrollTransactionForm(request.POST, instance=txn)
        if form.is_valid():
            form.save()
            messages.success(request, 'Transaction updated successfully.')
            return redirect('transaction_list')
    else:
        form = PayrollTransactionForm(instance=txn)
    return render(request, 'transactions/form.html', {'form': form, 'title': 'Edit Transaction'})


@login_required
def transaction_delete(request, pk):
    if not is_admin(request.user):
        raise PermissionDenied
    txn = get_object_or_404(PayrollTransaction, pk=pk)
    if request.method == 'POST':
        txn.delete()
        messages.success(request, 'Transaction deleted.')
        return redirect('transaction_list')
    return render(request, 'transactions/confirm_delete.html', {'object': txn, 'type': 'transaction'})


# ---------------------------------------------------------------------------
# API – JSON endpoints for charts
# ---------------------------------------------------------------------------

@login_required
def api_chart_data(request):
    """Returns JSON for the dashboard charts."""
    base_qs = PayrollTransaction.objects

    # Normal users only get their own data
    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee:
            return JsonResponse({'by_type': [], 'by_status': [], 'monthly': []})
        base_qs = base_qs.filter(employee=employee)

    by_type = (
        base_qs
        .values('transaction_type')
        .annotate(count=Count('id'), total=Sum('amount'))
    )
    by_status = (
        base_qs
        .values('status')
        .annotate(count=Count('id'))
    )
    monthly = (
        base_qs
        .filter(status=PayrollTransaction.PaymentStatus.PAID)
        .annotate(month=TruncMonth('transaction_date'))
        .values('month')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )

    return JsonResponse({
        'by_type': list(by_type),
        'by_status': list(by_status),
        'monthly': [
            {'month': m['month'].strftime('%Y-%m'), 'total': float(m['total'])}
            for m in monthly
        ],
    })


# ---------------------------------------------------------------------------
# Payslip views
# ---------------------------------------------------------------------------

@login_required
def payslip_list(request):
    """View previous payslips with search and filter capabilities."""
    payslips = Payslip.objects.select_related('employee', 'employee__department')

    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee:
            messages.error(request, 'No employee profile linked to your account.')
            return redirect('dashboard')
        payslips = payslips.filter(employee=employee)

    # Filters
    pay_period = request.GET.get('period')
    department_id = request.GET.get('department')
    search_q = request.GET.get('q')

    if pay_period:
        payslips = payslips.filter(pay_period=pay_period)
    if department_id and is_admin(request.user):
        payslips = payslips.filter(employee__department_id=department_id)
    if search_q and is_admin(request.user):
        payslips = payslips.filter(
            Q(employee__first_name__icontains=search_q) |
            Q(employee__last_name__icontains=search_q) |
            Q(employee__employee_id__icontains=search_q) |
            Q(payslip_number__icontains=search_q)
        )

    # Distinct pay periods for the filter dropdown
    distinct_periods = Payslip.objects.values_list('pay_period', flat=True).distinct().order_by('-pay_period')
    departments = Department.objects.all()

    return render(request, 'transactions/payslip_list.html', {
        'payslips': payslips,
        'distinct_periods': distinct_periods,
        'departments': departments,
        'selected_period': pay_period or '',
        'selected_department': int(department_id) if department_id and department_id.isdigit() else '',
        'search_q': search_q or '',
        'is_admin': is_admin(request.user),
    })


@login_required
def payslip_detail(request, pk):
    """View a single itemized payslip breakdown."""
    payslip = get_object_or_404(Payslip.objects.select_related('employee', 'employee__department'), pk=pk)

    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee or payslip.employee_id != employee.pk:
            raise PermissionDenied

    return render(request, 'transactions/payslip_detail.html', {
        'payslip': payslip,
        'is_admin': is_admin(request.user),
    })


@login_required
def payslip_generate(request):
    """Automatically generate monthly salary slips for employees."""
    if not is_admin(request.user):
        raise PermissionDenied

    if request.method == 'POST':
        form = PayslipGenerateForm(request.POST)
        if form.is_valid():
            pay_period = form.cleaned_data['pay_period']
            payment_date = form.cleaned_data['payment_date']
            target_employee = form.cleaned_data.get('employee')
            payment_method = form.cleaned_data.get('payment_method')
            create_txn = form.cleaned_data.get('create_transaction', True)

            employees = [target_employee] if target_employee else Employee.objects.filter(
                employment_status=Employee.EmploymentStatus.ACTIVE
            )

            created_count = 0
            updated_count = 0

            for emp in employees:
                # Calculate salary breakdown from base_salary
                base = emp.base_salary or Decimal('0.00')
                basic = round(base * Decimal('0.50'), 2)
                hra = round(basic * Decimal('0.40'), 2)
                conveyance = min(Decimal('1600.00'), max(Decimal('0'), base - basic - hra))
                medical = min(Decimal('1250.00'), max(Decimal('0'), base - basic - hra - conveyance))
                special = max(Decimal('0'), base - (basic + hra + conveyance + medical))

                pf = round(basic * Decimal('0.12'), 2)
                pt = Decimal('200.00') if base > Decimal('15000') else Decimal('0.00')
                tds = round(base * Decimal('0.05'), 2) if base > Decimal('50000') else Decimal('0.00')
                other_ded = Decimal('0.00')

                gross = basic + hra + conveyance + medical + special
                total_ded = pf + pt + tds + other_ded
                net = gross - total_ded

                # Optional transaction creation / link
                txn = None
                if create_txn:
                    txn, _ = PayrollTransaction.objects.get_or_create(
                        employee=emp,
                        pay_period=pay_period,
                        transaction_type=PayrollTransaction.TransactionType.SALARY,
                        defaults={
                            'amount': net,
                            'description': f'Monthly Salary payment for {emp.full_name} – {pay_period}',
                            'payment_method': payment_method,
                            'status': PayrollTransaction.PaymentStatus.PAID,
                            'transaction_date': payment_date,
                            'processed_by': request.user,
                        }
                    )

                payslip, created = Payslip.objects.update_or_create(
                    employee=emp,
                    pay_period=pay_period,
                    defaults={
                        'payment_date': payment_date,
                        'basic_salary': basic,
                        'hra': hra,
                        'conveyance_allowance': conveyance,
                        'medical_allowance': medical,
                        'special_allowance': special,
                        'gross_salary': gross,
                        'provident_fund': pf,
                        'professional_tax': pt,
                        'income_tax': tds,
                        'other_deductions': other_ded,
                        'total_deductions': total_ded,
                        'net_salary': net,
                        'payment_status': PayrollTransaction.PaymentStatus.PAID,
                        'payment_method': payment_method,
                        'transaction': txn,
                    }
                )

                if created:
                    created_count += 1
                else:
                    updated_count += 1

            messages.success(
                request,
                f'Payslips for {pay_period} processed: {created_count} generated, {updated_count} updated.'
            )
            return redirect('payslip_list')
    else:
        form = PayslipGenerateForm()

    return render(request, 'transactions/payslip_generate.html', {'form': form})


@login_required
def payslip_pdf(request, pk):
    """Generate and download a PDF version of the payslip."""
    payslip = get_object_or_404(Payslip.objects.select_related('employee', 'employee__department'), pk=pk)

    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee or payslip.employee_id != employee.pk:
            raise PermissionDenied

    pdf_buffer = generate_payslip_pdf(payslip)
    filename = f"{payslip.payslip_number}.pdf"
    response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# ---------------------------------------------------------------------------
# Reports and Exports
# ---------------------------------------------------------------------------

@login_required
def transaction_export(request, file_format):
    """Export filtered transactions to Excel (.xlsx) or CSV (.csv)."""
    txns = PayrollTransaction.objects.select_related('employee', 'employee__department', 'processed_by')

    if not is_admin(request.user):
        employee = get_employee_for_user(request.user)
        if not employee:
            raise PermissionDenied
        txns = txns.filter(employee=employee)

    status = request.GET.get('status')
    txn_type = request.GET.get('type')
    employee_q = request.GET.get('q')

    if status:
        txns = txns.filter(status=status)
    if txn_type:
        txns = txns.filter(transaction_type=txn_type)
    if employee_q and is_admin(request.user):
        txns = txns.filter(
            Q(employee__first_name__icontains=employee_q) |
            Q(employee__last_name__icontains=employee_q) |
            Q(employee__employee_id__icontains=employee_q)
        )

    if file_format == 'excel':
        return export_transactions_excel(txns)
    return export_transactions_csv(txns)


def _get_monthly_payroll_data(period):
    """Gather comprehensive monthly payroll metrics, department costs, and employee registers."""
    payslips = Payslip.objects.filter(pay_period=period).select_related('employee', 'employee__department')

    total_headcount = payslips.count()
    total_basic = payslips.aggregate(s=Sum('basic_salary'))['s'] or Decimal('0.00')
    total_hra = payslips.aggregate(s=Sum('hra'))['s'] or Decimal('0.00')
    total_conveyance = payslips.aggregate(s=Sum('conveyance_allowance'))['s'] or Decimal('0.00')
    total_medical = payslips.aggregate(s=Sum('medical_allowance'))['s'] or Decimal('0.00')
    total_special = payslips.aggregate(s=Sum('special_allowance'))['s'] or Decimal('0.00')
    total_gross = payslips.aggregate(s=Sum('gross_salary'))['s'] or Decimal('0.00')
    total_allowances = total_hra + total_conveyance + total_medical + total_special

    total_pf = payslips.aggregate(s=Sum('provident_fund'))['s'] or Decimal('0.00')
    total_pt = payslips.aggregate(s=Sum('professional_tax'))['s'] or Decimal('0.00')
    total_tds = payslips.aggregate(s=Sum('income_tax'))['s'] or Decimal('0.00')
    total_other_ded = payslips.aggregate(s=Sum('other_deductions'))['s'] or Decimal('0.00')
    total_deductions = payslips.aggregate(s=Sum('total_deductions'))['s'] or Decimal('0.00')
    total_net = payslips.aggregate(s=Sum('net_salary'))['s'] or Decimal('0.00')

    summary = {
        'total_headcount': total_headcount,
        'total_basic': total_basic,
        'total_hra': total_hra,
        'total_conveyance': total_conveyance,
        'total_medical': total_medical,
        'total_special': total_special,
        'total_gross': total_gross,
        'total_allowances': total_allowances,
        'total_pf': total_pf,
        'total_pt': total_pt,
        'total_tds': total_tds,
        'total_other_ded': total_other_ded,
        'total_deductions': total_deductions,
        'total_net': total_net,
    }

    # Department-wise breakdown for this period
    dept_map = {}
    for slip in payslips:
        d_name = slip.employee.department.name if (slip.employee and slip.employee.department) else 'Unassigned'
        if d_name not in dept_map:
            dept_map[d_name] = {'name': d_name, 'count': 0, 'gross': Decimal('0.00'), 'deductions': Decimal('0.00'), 'net': Decimal('0.00')}
        dept_map[d_name]['count'] += 1
        dept_map[d_name]['gross'] += (slip.gross_salary or Decimal('0.00'))
        dept_map[d_name]['deductions'] += (slip.total_deductions or Decimal('0.00'))
        dept_map[d_name]['net'] += (slip.net_salary or Decimal('0.00'))

    dept_data = sorted(dept_map.values(), key=lambda x: x['net'], reverse=True)

    # Employee register
    employee_rows = []
    for slip in payslips:
        e = slip.employee
        employee_rows.append({
            'employee_id': e.employee_id,
            'full_name': e.full_name,
            'department': e.department.name if e.department else '—',
            'designation': e.designation or '—',
            'basic': slip.basic_salary or Decimal('0.00'),
            'hra': slip.hra or Decimal('0.00'),
            'conveyance': slip.conveyance_allowance or Decimal('0.00'),
            'medical': slip.medical_allowance or Decimal('0.00'),
            'special': slip.special_allowance or Decimal('0.00'),
            'gross': slip.gross_salary or Decimal('0.00'),
            'pf': slip.provident_fund or Decimal('0.00'),
            'pt': slip.professional_tax or Decimal('0.00'),
            'tds': slip.income_tax or Decimal('0.00'),
            'deductions': slip.total_deductions or Decimal('0.00'),
            'net': slip.net_salary or Decimal('0.00'),
            'bank_name': e.bank_name or '—',
            'bank_account': e.bank_account_number or '—',
            'ifsc': e.ifsc_code or '—',
            'status': slip.get_payment_status_display(),
            'pk': slip.pk,
        })

    return summary, dept_data, employee_rows


@login_required
def monthly_report(request):
    """Executive company payment and payroll analytics report with month picker."""
    if not is_admin(request.user):
        raise PermissionDenied

    import datetime
    distinct_periods = list(
        Payslip.objects.values_list('pay_period', flat=True).distinct().order_by('-pay_period')
    )

    now = datetime.date.today()
    default_period = distinct_periods[0] if distinct_periods else now.strftime('%Y-%m')
    selected_period = request.GET.get('period', default_period)

    summary, dept_data, employee_rows = _get_monthly_payroll_data(selected_period)

    context = {
        'selected_period': selected_period,
        'distinct_periods': distinct_periods,
        'summary': summary,
        'dept_data': dept_data,
        'employee_rows': employee_rows,
    }
    return render(request, 'transactions/monthly_report.html', context)


@login_required
def monthly_report_export(request, file_format):
    """Export monthly payroll report to PDF, Excel, or CSV."""
    if not is_admin(request.user):
        raise PermissionDenied

    import datetime
    period = request.GET.get('period')
    if not period:
        distinct_periods = list(
            Payslip.objects.values_list('pay_period', flat=True).distinct().order_by('-pay_period')
        )
        period = distinct_periods[0] if distinct_periods else datetime.date.today().strftime('%Y-%m')

    summary, dept_data, employee_rows = _get_monthly_payroll_data(period)

    if file_format == 'pdf':
        pdf_buffer = generate_monthly_payroll_report_pdf(period, summary, dept_data, employee_rows)
        response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Payroll_Summary_Report_{period}.pdf"'
        return response
    elif file_format == 'excel':
        return export_monthly_payroll_excel(period, summary, dept_data, employee_rows)
    return export_monthly_payroll_csv(period, employee_rows)
