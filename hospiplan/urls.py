"""
URL configuration for hospiplan project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from . import views

urlpatterns = [
    path('admin/', admin.site.urls),

    # API
    path('api/staff/', views.staff_list_create, name='staff-list-create'),
    path('api/staff/<int:staff_id>/', views.staff_detail, name='staff-detail'),
    path('api/shifts/', views.shift_list_create, name='shift-list-create'),
    path('api/shifts/<int:shift_id>/', views.shift_detail, name='shift-detail'),
    path('api/care-units/', views.careunit_list, name='careunit-list'),
    path('api/shift-types/', views.shifttype_list, name='shifttype-list'),
    path('api/absences/', views.absence_list_create, name='absence-list-create'),
    path('api/absences/<int:absence_id>/', views.absence_detail, name='absence-detail'),
    path('api/assignments/', views.assignment_list_create, name='assignment-list-create'),
    path('api/assignments/<int:assignment_id>/', views.assignment_detail, name='assignment-detail'),

    # Frontend pages
    path('', views.home_page, name='ui-home'),
    path('ui/staff/', views.staff_page, name='ui-staff'),
    path('ui/shifts/', views.shifts_page, name='ui-shifts'),
    path('ui/shifts/new/', views.shift_create_page, name='ui-shift-create'),
    path('ui/assignments/new/', views.assignment_create_page, name='ui-assignment-create'),
    path('ui/planning/', views.planning_page, name='ui-planning'),
]
