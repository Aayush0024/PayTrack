"""
Forms for creating and updating employees, departments, and transactions.
"""

import datetime
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Department, Employee, PayrollTransaction, Payslip


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ['name', 'code', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = [
            'employee_id', 'first_name', 'last_name', 'email', 'phone',
            'department', 'designation', 'base_salary',
            'bank_name', 'bank_account_number', 'ifsc_code',
            'employment_status', 'hire_date',
        ]
        widgets = {
            'hire_date': forms.DateInput(attrs={'type': 'date'}),
            'base_salary': forms.NumberInput(attrs={'step': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['employee_id'].required = False
        self.fields['employee_id'].widget.attrs.update({
            'placeholder': 'Leave blank to auto-generate (e.g. EMP013)'
        })
        self.fields['bank_account_number'].widget.attrs.update({
            'placeholder': 'e.g. 123456789012'
        })
        self.fields['bank_name'].widget.attrs.update({
            'placeholder': 'e.g. HDFC Bank, SBI'
        })
        self.fields['ifsc_code'].widget.attrs.update({
            'placeholder': 'e.g. HDFC0001234'
        })


class PayrollTransactionForm(forms.ModelForm):
    class Meta:
        model = PayrollTransaction
        fields = [
            'employee', 'transaction_type', 'amount', 'description',
            'payment_method', 'pay_period', 'transaction_date',
        ]
        widgets = {
            'transaction_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active employees in the dropdown
        self.fields['employee'].queryset = Employee.objects.filter(
            employment_status=Employee.EmploymentStatus.ACTIVE
        )


class TransactionStatusForm(forms.Form):
    """Form to update the status of a transaction (used in the detail view)."""

    STATUS_CHOICES = [('', '--- Select status ---')] + PayrollTransaction.PaymentStatus.choices
    new_status = forms.ChoiceField(choices=STATUS_CHOICES)
    remark = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}))


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name')


class PayslipGenerateForm(forms.Form):
    """Form to generate payslips for a given pay period."""

    pay_period = forms.CharField(
        max_length=7,
        label="Pay Period (YYYY-MM)",
        initial=datetime.date.today().strftime('%Y-%m'),
        widget=forms.TextInput(attrs={'type': 'month', 'class': 'form-control'}),
        help_text="Select Year and Month (e.g. 2026-11)"
    )
    payment_date = forms.DateField(
        label="Payment Date",
        initial=datetime.date.today,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    employee = forms.ModelChoiceField(
        queryset=Employee.objects.filter(employment_status=Employee.EmploymentStatus.ACTIVE),
        required=False,
        empty_label="All Active Employees",
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Generate for a specific employee or all active employees"
    )
    payment_method = forms.ChoiceField(
        choices=PayrollTransaction.PaymentMethod.choices,
        initial=PayrollTransaction.PaymentMethod.BANK_TRANSFER,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    create_transaction = forms.BooleanField(
        required=False,
        initial=True,
        label="Also create matching Payroll Transaction (if not already existing)",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
