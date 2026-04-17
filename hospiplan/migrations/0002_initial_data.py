# Generated migration to add initial data

from django.db import migrations


def add_initial_data(apps, schema_editor):
    """Add initial shift types, services, and care units"""
    ShiftType = apps.get_model('hospiplan', 'ShiftType')
    Service = apps.get_model('hospiplan', 'Service')
    CareUnit = apps.get_model('hospiplan', 'CareUnit')
    
    # Create shift types if they don't exist
    if not ShiftType.objects.filter(name='Garde de jour').exists():
        ShiftType.objects.create(
            name='Garde de jour',
            duration_hours=8,
            requires_rest_after=False
        )
    if not ShiftType.objects.filter(name='Garde de nuit').exists():
        ShiftType.objects.create(
            name='Garde de nuit',
            duration_hours=8,
            requires_rest_after=True
        )
    
    # Get or create service
    service = None
    try:
        service = Service.objects.get(id=1)
    except Service.DoesNotExist:
        service = Service.objects.create(
            id=1,
            name='Urgences',
            bed_capacity=20,
            criticality_level=3
        )
    
    # Create care units if they don't exist
    care_units_to_create = ['Urgences - A', 'Urgences - B', 'Urgences - C']
    for cu_name in care_units_to_create:
        if not CareUnit.objects.filter(name=cu_name).exists():
            CareUnit.objects.create(name=cu_name, service=service)


def reverse_initial_data(apps, schema_editor):
    """Reverse: delete initial data"""
    ShiftType = apps.get_model('hospiplan', 'ShiftType')
    Service = apps.get_model('hospiplan', 'Service')
    CareUnit = apps.get_model('hospiplan', 'CareUnit')
    
    ShiftType.objects.filter(name__in=['Garde de jour', 'Garde de nuit']).delete()
    CareUnit.objects.filter(name__in=['Urgences - A', 'Urgences - B', 'Urgences - C']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('hospiplan', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(add_initial_data, reverse_initial_data),
    ]
