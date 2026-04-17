import json
from datetime import datetime, date, timedelta

from django.db.models import Q
from django.http import JsonResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, render
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.csrf import csrf_exempt

from .models import (
    Absence,
    AbsenceType,
    CareUnit,
    Contract,
    ContractType,
    Preference,
    Rule,
    Shift,
    ShiftAssignment,
    ShiftRequiredCertification,
    ShiftType,
    Staff,
    StaffCertification,
    StaffRole,
)


def json_request_body(request):
    try:
        return json.loads(request.body.decode('utf-8') or '{}')
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def error_response(message, status=400):
    return JsonResponse({'error': message}, status=status)


def serialize_staff(staff):
    return {
        'id': staff.id,
        'first_name': staff.first_name,
        'last_name': staff.last_name,
        'email': staff.email,
        'phone': staff.phone,
        'is_active': staff.is_active,
        'created_at': staff.created_at.isoformat() if staff.created_at else None,
    }


def serialize_shift(shift):
    return {
        'id': shift.id,
        'care_unit_id': shift.care_unit_id,
        'care_unit_name': shift.care_unit.name if shift.care_unit else None,
        'shift_type_id': shift.shift_type_id,
        'shift_type_name': shift.shift_type.name if shift.shift_type else None,
        'start_datetime': shift.start_datetime.isoformat(),
        'end_datetime': shift.end_datetime.isoformat(),
        'min_staff': shift.min_staff,
        'max_staff': shift.max_staff,
    }


def serialize_assignment(assignment):
    return {
        'id': assignment.id,
        'staff_id': assignment.staff_id,
        'shift_id': assignment.shift_id,
        'assigned_at': assignment.assigned_at.isoformat() if assignment.assigned_at else None,
    }


def serialize_absence(absence):
    return {
        'id': absence.id,
        'staff_id': absence.staff_id,
        'absence_type_id': absence.absence_type_id,
        'start_date': absence.start_date.isoformat(),
        'expected_end_date': absence.expected_end_date.isoformat(),
        'actual_end_date': absence.actual_end_date.isoformat() if absence.actual_end_date else None,
        'is_planned': absence.is_planned,
    }


def serialize_careunit(care_unit):
    return {
        'id': care_unit.id,
        'name': care_unit.name,
        'service_id': care_unit.service_id,
    }


def serialize_shifttype(shift_type):
    return {
        'id': shift_type.id,
        'name': shift_type.name,
        'duration_hours': shift_type.duration_hours,
        'requires_rest_after': shift_type.requires_rest_after,
    }


def parse_datetime_field(value):
    if not value:
        return None
    dt = parse_datetime(value)
    if dt is None and isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            dt = None
    return dt


def parse_date_field(value):
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return parse_date(value)


def start_of_week(dt):
    weekday = dt.weekday()
    start = dt.date() - timedelta(days=weekday)
    return datetime.combine(start, datetime.min.time())


def time_overlap(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


# Constraint helpers

def get_service_threshold(shift):
    key = f'{shift.care_unit.service_id}:{shift.shift_type_id}'
    rule = Rule.objects.filter(rule_type='min_staff_service', name=key).first()
    if rule:
        return int(rule.value)
    return None


def get_rest_after_night_hours():
    rule = Rule.objects.filter(rule_type='rest_after_night').order_by('-valid_from').first()
    if rule:
        return int(rule.value)
    return 12


def get_active_contract(staff, reference_date):
    return Contract.objects.filter(
        staff=staff,
        start_date__lte=reference_date,
    ).filter(
        Q(end_date__isnull=True) | Q(end_date__gte=reference_date)
    ).order_by('-start_date').first()


def can_assign_no_overlap(staff, new_shift, ignore_assignment_id=None):
    assignments = ShiftAssignment.objects.filter(staff=staff)
    if ignore_assignment_id is not None:
        assignments = assignments.exclude(pk=ignore_assignment_id)

    for assignment in assignments.select_related('shift'):
        shift = assignment.shift
        if time_overlap(shift.start_datetime, shift.end_datetime, new_shift.start_datetime, new_shift.end_datetime):
            return False
    return True


def can_assign_certifications(staff, shift):
    shift_date = shift.start_datetime.date()
    required = ShiftRequiredCertification.objects.filter(shift=shift)
    for requirement in required:
        has_cert = StaffCertification.objects.filter(
            staff=staff,
            certification=requirement.certification,
            expiration_date__gte=shift_date,
        ).exists()
        if not has_cert:
            return False
    return True


def can_assign_if_not_absent(staff, shift):
    shift_date = shift.start_datetime.date()
    return not Absence.objects.filter(
        staff=staff,
        start_date__lte=shift_date,
    ).filter(
        Q(actual_end_date__isnull=True) | Q(actual_end_date__gte=shift_date)
    ).exists()


def can_assign_by_contract(staff, shift):
    shift_date = shift.start_datetime.date()
    active_contract = Contract.objects.filter(
        staff=staff,
        start_date__lte=shift_date,
    ).filter(
        Q(end_date__isnull=True) | Q(end_date__gte=shift_date)
    ).order_by('-start_date').first()
    if not active_contract:
        return False

    shift_type = shift.shift_type
    if shift_type and shift_type.name.lower() == 'nuit' and not active_contract.contract_type.night_shift_allowed:
        return False
    return True


def can_assign_after_night_rest(staff, shift):
    last_night = ShiftAssignment.objects.filter(
        staff=staff,
        shift__shift_type__requires_rest_after=True,
        shift__end_datetime__lte=shift.start_datetime,
    ).order_by('-shift__end_datetime').select_related('shift').first()

    if not last_night:
        return True

    required_rest = get_rest_after_night_hours()
    minimum_start = last_night.shift.end_datetime + timedelta(hours=required_rest)
    return shift.start_datetime >= minimum_start


def can_assign_weekly_quota(staff, shift, ignore_assignment_id=None):
    week_start = start_of_week(shift.start_datetime)
    week_end = week_start + timedelta(days=7)
    assignments = ShiftAssignment.objects.filter(
        staff=staff,
        shift__start_datetime__gte=week_start,
        shift__start_datetime__lt=week_end,
    )
    if ignore_assignment_id is not None:
        assignments = assignments.exclude(pk=ignore_assignment_id)

    total_hours = 0.0
    for assignment in assignments.select_related('shift'):
        s = assignment.shift
        total_hours += (s.end_datetime - s.start_datetime).total_seconds() / 3600.0

    total_hours += (shift.end_datetime - shift.start_datetime).total_seconds() / 3600.0

    active_contract = Contract.objects.filter(
        staff=staff,
        start_date__lte=shift.start_datetime.date(),
    ).filter(
        Q(end_date__isnull=True) | Q(end_date__gte=shift.start_datetime.date())
    ).order_by('-start_date').first()
    if not active_contract:
        return False

    return total_hours <= float(active_contract.contract_type.max_hours_per_week)


def can_assign_hard_preferences(staff, shift):
    shift_date = shift.start_datetime.date()
    hard_prefs = Preference.objects.filter(
        staff=staff,
        is_hard_constraint=True,
        start_date__lte=shift_date,
        end_date__gte=shift_date,
    )
    for pref in hard_prefs:
        if pref.type.lower() == 'jours de repos':
            if shift.start_datetime.weekday() >= 5:
                return False
        if pref.type.lower() == 'matin':
            if shift.start_datetime.hour >= 12:
                return False
        if pref.type.lower() == 'soir':
            if shift.start_datetime.hour < 12:
                return False
    return True


def can_modify_assignment_service_threshold(shift, removing=False):
    threshold = get_service_threshold(shift)
    if threshold is None:
        return True
    assigned_count = ShiftAssignment.objects.filter(shift=shift).count()
    if removing:
        assigned_count -= 1
    return assigned_count >= threshold


def validate_assignment(staff, shift, ignore_assignment_id=None):
    errors = []
    if not can_assign_no_overlap(staff, shift, ignore_assignment_id=ignore_assignment_id):
        errors.append('Le soignant est déjà affecté à un poste dont la plage horaire se chevauche.')
    if not can_assign_certifications(staff, shift):
        errors.append('Le soignant ne possède pas toutes les certifications requises ou elles sont expirées.')
    if not can_assign_if_not_absent(staff, shift):
        errors.append('Le soignant est en absence déclarée sur cette date.')
    if not can_assign_by_contract(staff, shift):
        errors.append('Le contrat actif n’autorise pas ce type de garde.')
    if not can_assign_after_night_rest(staff, shift):
        errors.append('Le repos réglementaire après une garde de nuit n’est pas respecté.')
    if not can_assign_weekly_quota(staff, shift, ignore_assignment_id=ignore_assignment_id):
        errors.append('Le quota d’heures hebdomadaires contractuelles est dépassé.')
    if not can_assign_hard_preferences(staff, shift):
        errors.append('Les contraintes impératives du soignant ne sont pas respectées.')
    return errors


# CRUD endpoints

@csrf_exempt
def staff_list_create(request):
    if request.method == 'GET':
        staff = Staff.objects.all()
        return JsonResponse([serialize_staff(s) for s in staff], safe=False)

    if request.method == 'POST':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        required_fields = ['first_name', 'last_name', 'email']
        if not all(field in data for field in required_fields):
            return error_response('Champs requis manquants: first_name, last_name, email.')
        staff = Staff.objects.create(
            first_name=data['first_name'],
            last_name=data['last_name'],
            email=data['email'],
            phone=data.get('phone', ''),
            is_active=data.get('is_active', True),
        )
        return JsonResponse(serialize_staff(staff), status=201)

    return HttpResponseNotAllowed(['GET', 'POST'])


@csrf_exempt
def staff_detail(request, staff_id):
    staff = get_object_or_404(Staff, pk=staff_id)
    if request.method == 'GET':
        return JsonResponse(serialize_staff(staff))

    if request.method == 'PUT':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        for field in ['first_name', 'last_name', 'email', 'phone', 'is_active']:
            if field in data:
                setattr(staff, field, data[field])
        staff.save()
        return JsonResponse(serialize_staff(staff))

    if request.method == 'DELETE':
        staff.delete()
        return JsonResponse({'deleted': True})

    return HttpResponseNotAllowed(['GET', 'PUT', 'DELETE'])


@csrf_exempt
def shift_list_create(request):
    if request.method == 'GET':
        shifts = Shift.objects.all()
        return JsonResponse([serialize_shift(s) for s in shifts], safe=False)

    if request.method == 'POST':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        required_fields = ['care_unit_id', 'shift_type_id', 'start_datetime', 'end_datetime', 'min_staff', 'max_staff']
        if not all(field in data for field in required_fields):
            return error_response('Champs requis manquants pour Shift.')

        care_unit = get_object_or_404(CareUnit, pk=data['care_unit_id'])
        shift_type = get_object_or_404(ShiftType, pk=data['shift_type_id'])
        start_dt = parse_datetime_field(data['start_datetime'])
        end_dt = parse_datetime_field(data['end_datetime'])
        if not start_dt or not end_dt:
            return error_response('Dates de début/fin invalides.')
        shift = Shift.objects.create(
            care_unit=care_unit,
            shift_type=shift_type,
            start_datetime=start_dt,
            end_datetime=end_dt,
            min_staff=data['min_staff'],
            max_staff=data['max_staff'],
        )
        return JsonResponse(serialize_shift(shift), status=201)

    return HttpResponseNotAllowed(['GET', 'POST'])


@csrf_exempt
def shift_detail(request, shift_id):
    shift = get_object_or_404(Shift, pk=shift_id)
    if request.method == 'GET':
        return JsonResponse(serialize_shift(shift))

    if request.method == 'PUT':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        if 'care_unit_id' in data:
            shift.care_unit = get_object_or_404(CareUnit, pk=data['care_unit_id'])
        if 'shift_type_id' in data:
            shift.shift_type = get_object_or_404(ShiftType, pk=data['shift_type_id'])
        if 'start_datetime' in data:
            dt = parse_datetime_field(data['start_datetime'])
            if not dt:
                return error_response('start_datetime invalide.')
            shift.start_datetime = dt
        if 'end_datetime' in data:
            dt = parse_datetime_field(data['end_datetime'])
            if not dt:
                return error_response('end_datetime invalide.')
            shift.end_datetime = dt
        if 'min_staff' in data:
            shift.min_staff = data['min_staff']
        if 'max_staff' in data:
            shift.max_staff = data['max_staff']
        shift.save()
        return JsonResponse(serialize_shift(shift))

    if request.method == 'DELETE':
        shift.delete()
        return JsonResponse({'deleted': True})

    return HttpResponseNotAllowed(['GET', 'PUT', 'DELETE'])


@csrf_exempt
def absence_list_create(request):
    if request.method == 'GET':
        absences = Absence.objects.all()
        return JsonResponse([serialize_absence(a) for a in absences], safe=False)

    if request.method == 'POST':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        required_fields = ['staff_id', 'absence_type_id', 'start_date', 'expected_end_date', 'is_planned']
        if not all(field in data for field in required_fields):
            return error_response('Champs requis manquants pour Absence.')

        staff = get_object_or_404(Staff, pk=data['staff_id'])
        absence_type = get_object_or_404(AbsenceType, pk=data['absence_type_id'])
        start_date = parse_date_field(data['start_date'])
        expected_end_date = parse_date_field(data['expected_end_date'])
        actual_end_date = parse_date_field(data.get('actual_end_date'))
        if not start_date or not expected_end_date:
            return error_response('Dates de début/fin invalides.')

        absence = Absence.objects.create(
            staff=staff,
            absence_type=absence_type,
            start_date=start_date,
            expected_end_date=expected_end_date,
            actual_end_date=actual_end_date,
            is_planned=data['is_planned'],
        )
        return JsonResponse(serialize_absence(absence), status=201)

    return HttpResponseNotAllowed(['GET', 'POST'])


@csrf_exempt
def absence_detail(request, absence_id):
    absence = get_object_or_404(Absence, pk=absence_id)
    if request.method == 'GET':
        return JsonResponse(serialize_absence(absence))

    if request.method == 'PUT':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        if 'staff_id' in data:
            absence.staff = get_object_or_404(Staff, pk=data['staff_id'])
        if 'absence_type_id' in data:
            absence.absence_type = get_object_or_404(AbsenceType, pk=data['absence_type_id'])
        if 'start_date' in data:
            dt = parse_date_field(data['start_date'])
            if not dt:
                return error_response('start_date invalide.')
            absence.start_date = dt
        if 'expected_end_date' in data:
            dt = parse_date_field(data['expected_end_date'])
            if not dt:
                return error_response('expected_end_date invalide.')
            absence.expected_end_date = dt
        if 'actual_end_date' in data:
            absence.actual_end_date = parse_date_field(data['actual_end_date'])
        if 'is_planned' in data:
            absence.is_planned = data['is_planned']
        absence.save()
        return JsonResponse(serialize_absence(absence))

    if request.method == 'DELETE':
        absence.delete()
        return JsonResponse({'deleted': True})

    return HttpResponseNotAllowed(['GET', 'PUT', 'DELETE'])


@csrf_exempt
def assignment_list_create(request):
    if request.method == 'GET':
        assignments = ShiftAssignment.objects.all()
        return JsonResponse([serialize_assignment(a) for a in assignments], safe=False)

    if request.method == 'POST':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        if 'staff_id' not in data or 'shift_id' not in data:
            return error_response('Champs requis manquants pour ShiftAssignment.')

        staff = get_object_or_404(Staff, pk=data['staff_id'])
        shift = get_object_or_404(Shift, pk=data['shift_id'])
        errors = validate_assignment(staff, shift)
        if errors:
            return JsonResponse({'errors': errors}, status=400)

        assignment = ShiftAssignment.objects.create(staff=staff, shift=shift)
        return JsonResponse(serialize_assignment(assignment), status=201)

    return HttpResponseNotAllowed(['GET', 'POST'])


@csrf_exempt
def assignment_detail(request, assignment_id):
    assignment = get_object_or_404(ShiftAssignment, pk=assignment_id)
    if request.method == 'GET':
        return JsonResponse(serialize_assignment(assignment))

    if request.method == 'PUT':
        data = json_request_body(request)
        if data is None:
            return error_response('JSON invalide.')
        if 'staff_id' in data:
            assignment.staff = get_object_or_404(Staff, pk=data['staff_id'])
        if 'shift_id' in data:
            assignment.shift = get_object_or_404(Shift, pk=data['shift_id'])

        errors = validate_assignment(assignment.staff, assignment.shift, ignore_assignment_id=assignment.id)
        if errors:
            return JsonResponse({'errors': errors}, status=400)

        assignment.save()
        return JsonResponse(serialize_assignment(assignment))

    if request.method == 'DELETE':
        if not can_modify_assignment_service_threshold(assignment.shift, removing=True):
            return error_response('Suppression impossible : seuil de sécurité du service non respecté.', status=400)
        assignment.delete()
        return JsonResponse({'deleted': True})

    return HttpResponseNotAllowed(['GET', 'PUT', 'DELETE'])


@csrf_exempt
def careunit_list(request):
    if request.method == 'GET':
        care_units = CareUnit.objects.all()
        return JsonResponse([serialize_careunit(cu) for cu in care_units], safe=False)
    return HttpResponseNotAllowed(['GET'])


@csrf_exempt
def shifttype_list(request):
    if request.method == 'GET':
        shift_types = ShiftType.objects.all()
        return JsonResponse([serialize_shifttype(st) for st in shift_types], safe=False)
    return HttpResponseNotAllowed(['GET'])


def home_page(request):
    return render(request, 'hospiplan/home.html')


def home_page(request):
    return render(request, 'hospiplan/home.html')


def staff_page(request):
    return render(request, 'hospiplan/staff.html')


def shifts_page(request):
    return render(request, 'hospiplan/shifts.html')


def shift_create_page(request):
    return render(request, 'hospiplan/shift_create.html')


def assignment_create_page(request):
    return render(request, 'hospiplan/assignment_create.html')


def planning_page(request):
    return render(request, 'hospiplan/planning.html')
