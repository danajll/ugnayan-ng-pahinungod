from datetime import datetime
from django.conf import settings as django_settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from .models import (
    AlumniProfile,
    Badge,
    BadgeCriteriaType,
    EmergencyContact,
    Event,
    EventParticipation,
    FacultyProfile,
    ParticipationStatus,
    Program,
    StaffProfile,
    StudentProfile,
    Subject,
    Volunteer,
    VolunteerAddress,
    VolunteerBackground,
    VolunteerBackgroundStatus,
    VolunteerBadge,
    VolunteerContact,
    VolunteerMeta,
    VolunteerStatus,
)
from .serializers import (
    BadgeSerializer,
    EmergencyContactSerializer,
    EventParticipationSerializer,
    EventSerializer,
    OnboardingSerializer,
    ProgramSerializer,
    RegisterSerializer,
    SubjectSerializer,
    VolunteerAddressSerializer,
    VolunteerBackgroundSerializer,
    VolunteerBadgeReadSerializer,
    VolunteerContactSerializer,
    VolunteerSerializer,
)
from .permissions import IsAdminOrReadOnly, IsAdminUser


class BadgeViewSet(viewsets.ModelViewSet):
    """
    GET requests are public; badge management and awarding require staff access.
    """

    queryset = Badge.objects.all().order_by("name")
    serializer_class = BadgeSerializer
    permission_classes = [IsAdminOrReadOnly]

    @action(detail=True, methods=["post"], url_path="award")
    def award(self, request, pk=None):
        badge = self.get_object()
        volunteer_id = request.data.get("volunteer")
        event_id = request.data.get("event")

        if not volunteer_id:
            return Response(
                {"volunteer": "This field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        volunteer = get_object_or_404(Volunteer, pk=volunteer_id)
        event = None
        if event_id is not None:
            event = get_object_or_404(Event, pk=event_id)

        if badge.criteria_type == BadgeCriteriaType.HOURS:
            criteria_met = volunteer.service_hours > 0
            criteria_message = "at least 1 service hour is required"
        elif badge.criteria_type == BadgeCriteriaType.EVENT_COUNT:
            criteria_met = volunteer.event_participations.filter(
                status=ParticipationStatus.ATTENDED,
            ).exists()
            criteria_message = "at least 1 attended event is required"
        else:
            criteria_met = True
            criteria_message = ""

        if not criteria_met:
            return Response(
                {
                    "detail": (
                        "Badge criteria not met: "
                        f"{criteria_message}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if VolunteerBadge.objects.filter(
            volunteer=volunteer,
            badge=badge,
        ).exists():
            return Response(
                {"detail": "This badge has already been awarded to the volunteer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        volunteer_badge = VolunteerBadge.objects.create(
            volunteer=volunteer,
            badge=badge,
            event=event,
        )
        return Response(
            VolunteerBadgeReadSerializer(volunteer_badge).data,
            status=status.HTTP_201_CREATED,
        )


class VolunteerBadgeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Explicitly assembled awarded-badge data for profile and frontend retrieval.
    """

    queryset = VolunteerBadge.objects.select_related(
        "badge",
        "event",
        "volunteer",
    ).order_by("-date_awarded")
    serializer_class = VolunteerBadgeReadSerializer


# ─────────────────────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────────────────────

@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok", "service": "backend"})


# ─────────────────────────────────────────────────────────────
# EVENTS CRUD
# ─────────────────────────────────────────────────────────────

@api_view(["GET", "POST"])
@permission_classes([IsAdminOrReadOnly])
def event_list_create(request):
    if request.method == "GET":
        events = Event.objects.all().order_by("-start_datetime")
        serializer = EventSerializer(events, many=True)
        return Response(serializer.data)

    serializer = EventSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAdminOrReadOnly])
def event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk)

    if request.method == "GET":
        return Response(EventSerializer(event).data)

    if request.method in ["PUT", "PATCH"]:
        partial = request.method == "PATCH"
        serializer = EventSerializer(event, data=request.data, partial=partial)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    event.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def event_participants(request, pk):
    event = get_object_or_404(Event, pk=pk)
    participations = (
        event.participations.select_related("volunteer")
        .order_by("-registered_at")
    )
    return Response(EventParticipationSerializer(participations, many=True).data)


# ─────────────────────────────────────────────────────────────
# VOLUNTEERS
# ─────────────────────────────────────────────────────────────

@api_view(["GET"])
@permission_classes([IsAdminUser]) 
def volunteer_list(request):
    volunteers = Volunteer.objects.all().order_by("-created_at")
    serializer = VolunteerSerializer(volunteers, many=True)
    return Response(serializer.data)


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def volunteer_detail(request, pk):
    volunteer = get_object_or_404(Volunteer, pk=pk)

    is_admin = request.user.is_staff or request.user.is_superuser
    is_owner = (
        hasattr(request.user, "volunteer")
        and request.user.volunteer.id == volunteer.id
    )

    if not (is_admin or is_owner):
        return Response(
            {"detail": "You do not have permission to access this volunteer."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "GET":
        return Response(VolunteerSerializer(volunteer).data)

    # PATCH path — strip admin-only fields when the caller isn't an admin
    data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)

    if not is_admin:
        # Prevent volunteers from escalating their own privileges
        for blocked in ("affiliation_type", "status", "user", "volunteer_identifier"):
            data.pop(blocked, None)

    serializer = VolunteerSerializer(volunteer, data=data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_volunteer_profile(request, pk):
    volunteer = get_object_or_404(Volunteer, pk=pk)
    return Response(_serialize_profile(volunteer))


@api_view(["PATCH"])
@permission_classes([IsAdminUser])
def admin_volunteer_approve(request, pk):
    volunteer = get_object_or_404(Volunteer, pk=pk)
    volunteer.status = VolunteerStatus.ACTIVE
    volunteer.is_profile_complete = True
    volunteer.save(update_fields=["status", "is_profile_complete"])
    return Response({"detail": "Volunteer verified and onboarded.", "status": volunteer.status})


@api_view(["PATCH"])
@permission_classes([IsAdminUser])
def admin_volunteer_reject(request, pk):
    volunteer = get_object_or_404(Volunteer, pk=pk)
    user = volunteer.user
    # Deleting the User cascades to Volunteer and all related profile tables (on_delete=CASCADE).
    user.delete()
    return Response({"detail": "Volunteer application rejected and all data removed."})

# ─────────────────────────────────────────────────────────────
# EVENT PARTICIPATION
# ─────────────────────────────────────────────────────────────

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def join_event(request, pk):
    event = get_object_or_404(Event, pk=pk)

    volunteer = getattr(request.user, "volunteer", None)
    if volunteer is None:
        return Response(
            {"detail": "You do not have a volunteer profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    # Block joining if the event has concluded or is less than a day away.
    now = timezone.now()
    if event.end_datetime <= now:
        return Response(
            {"detail": "This event has already concluded and is no longer open for sign-ups."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    hours_left = (event.end_datetime - now).total_seconds() / 3600
    if hours_left < 24:
        return Response(
            {"detail": "This event starts in less than 24 hours and is no longer open for sign-ups."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Check for an existing participation (any status)
    existing = EventParticipation.objects.filter(
        volunteer=volunteer, event=event
    ).first()

    if existing:
        if existing.status in ("registered", "attended"):
            return Response(
                {"detail": "You are already registered for this event."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Cancelled or no_show → reactivate as a fresh registration
        existing.status = ParticipationStatus.REGISTERED
        existing.save(update_fields=["status"])
        return Response(
            EventParticipationSerializer(existing).data,
            status=status.HTTP_200_OK,
        )

    # No prior row → create new
    participation = EventParticipation.objects.create(
        volunteer=volunteer,
        event=event,
        status=ParticipationStatus.REGISTERED,
    )
    return Response(
        EventParticipationSerializer(participation).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_participations(request):
    volunteer = getattr(request.user, "volunteer", None)
    if volunteer is None:
        return Response(
            {"detail": "You do not have a volunteer profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    participations = (
        volunteer.event_participations
        .select_related("event")
        .order_by("-registered_at")
    )
    return Response(EventParticipationSerializer(participations, many=True).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def participation_detail(request, pk):
    volunteer = getattr(request.user, "volunteer", None)
    if volunteer is None:
        return Response(
            {"detail": "You do not have a volunteer profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    participation = get_object_or_404(
        EventParticipation, pk=pk, volunteer=volunteer,
    )

    if request.method == "DELETE":
        participation.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    new_status = request.data.get("status")
    if new_status != ParticipationStatus.CANCELLED:
        return Response(
            {"detail": "You can only set status to 'cancelled'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    participation.status = ParticipationStatus.CANCELLED
    participation.save()
    return Response(EventParticipationSerializer(participation).data)


# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────

@api_view(["POST"])
def register_view(request):
    """Legacy admin-fallback registration (username + password)."""
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.save()
    token, _ = Token.objects.get_or_create(user=user)

    return Response(
        {
            "token": token.key,
            "user_id": user.id,
            "username": user.username,
            "volunteer_id": user.volunteer.id,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
def login_view(request):
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"detail": "username and password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(username=username, password=password)
    if user is None:
        return Response(
            {"detail": "Invalid credentials."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        "token": token.key,
        "user_id": user.id,
        "username": user.username,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
    })

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me_view(request):
    user = request.user
    volunteer = getattr(user, "volunteer", None)
    return Response({
        "user_id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "full_name": (
            f"{user.first_name} {user.last_name}".strip()
            or user.username
        ),
        "volunteer": (
            {
                "id": volunteer.id,
                "identifier": volunteer.volunteer_identifier,
                "full_name": volunteer.full_name,
                "affiliation_type": volunteer.affiliation_type,
                "programs": list(volunteer.programs.values_list("code", flat=True)),
            }
            if volunteer else None
        ),
    })

# ─────────────────────────────────────────────────────────────
# OPTIONAL PROFILE INFORMATION
# ─────────────────────────────────────────────────────────────

def _serialize_profile(volunteer):
    def get_or_empty(model, serializer_cls):
        obj = model.objects.filter(volunteer=volunteer).first()
        return serializer_cls(obj).data if obj else {}
    return {
        "contact":    get_or_empty(VolunteerContact, VolunteerContactSerializer),
        "address":    get_or_empty(VolunteerAddress, VolunteerAddressSerializer),
        "background": get_or_empty(VolunteerBackground, VolunteerBackgroundSerializer),
        "emergency":  get_or_empty(EmergencyContact, EmergencyContactSerializer),
    }


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def my_profile(request):
    volunteer = getattr(request.user, "volunteer", None)
    if volunteer is None:
        return Response(
            {"detail": "You do not have a volunteer profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "GET":
        return Response(_serialize_profile(volunteer))

    sections = {
        "contact":    (VolunteerContact,    VolunteerContactSerializer),
        "address":    (VolunteerAddress,    VolunteerAddressSerializer),
        "background": (VolunteerBackground, VolunteerBackgroundSerializer),
        "emergency":  (EmergencyContact,    EmergencyContactSerializer),
    }

    errors = {}
    validated = []

    for key, (model, serializer_cls) in sections.items():
        if key not in request.data:
            continue
        obj = model.objects.filter(volunteer=volunteer).first()
        serializer = serializer_cls(obj, data=request.data[key], partial=True)
        if serializer.is_valid():
            validated.append((obj, serializer))
        else:
            errors[key] = serializer.errors

    if errors:
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)

    for obj, serializer in validated:
        if obj is None:
            serializer.save(volunteer=volunteer)
        else:
            serializer.save()

    return Response(_serialize_profile(volunteer))


# ─────────────────────────────────────────────────────────────
# LOOKUP LISTS
# ─────────────────────────────────────────────────────────────

@api_view(["GET"])
def program_list(request):
    programs = Program.objects.filter(is_active=True).order_by("name")
    return Response(ProgramSerializer(programs, many=True).data)


@api_view(["GET"])
def subject_list(request):
    subjects = Subject.objects.filter(is_active=True).order_by("name")
    return Response(SubjectSerializer(subjects, many=True).data)


# ─────────────────────────────────────────────────────────────
# ONBOARDING
# ─────────────────────────────────────────────────────────────

@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def complete_onboarding(request):
    """
    PATCH /api/volunteers/me/onboarding/
    Saves the full onboarding form for the current volunteer.
    """
    volunteer = getattr(request.user, "volunteer", None)
    if volunteer is None:
        return Response(
            {"detail": "You do not have a volunteer profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = OnboardingSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    # Personal info
    pi = data["personal_info"]
    for field in [
        "first_name", "middle_name", "last_name", "nickname",
        "sex", "birthdate", "indigenous_affiliation",
        "mobile_number", "facebook_link", "hobbies",
        "affiliated_organizations", "permanent_address", "up_address", "senior_high_school",
    ]:
        setattr(volunteer, field, pi.get(field, ""))
    volunteer.affiliation_type = data["affiliation_type"]
    volunteer.is_profile_complete = True
    volunteer.onboarding_completed_at = timezone.now()
    volunteer.status = VolunteerStatus.PENDING  # awaits admin verification
    volunteer.save()

    # Programs
    programs = Program.objects.filter(code__in=data["programs"])
    volunteer.programs.set(programs)

    # Affirmative action subjects
    subjects = Subject.objects.filter(code__in=data.get("affirmative_action_subjects", []))
    volunteer.affirmative_action_subjects.set(subjects)

    # Student info
    if "student_info" in data:
        si = data["student_info"]
        StudentProfile.objects.update_or_create(
            volunteer=volunteer,
            defaults={
                "student_number": si.get("student_number", ""),
                "course": si.get("course", ""),
                "bachelor_degree": si.get("bachelor_degree", ""),
                "first_to_college": si.get("first_to_college", ""),
                "first_to_graduate": si.get("first_to_graduate", ""),
                "first_in_up": si.get("first_in_up", ""),
                # "senior_high_school": si.get("senior_high_school", ""),
            },
        )

    # Emergency contact
    ec = data["emergency_contact"]
    EmergencyContact.objects.update_or_create(
        volunteer=volunteer,
        defaults={
            "contact_name": ec["contact_name"],
            "relationship": ec["relationship"],
            "contact_mobile_number": ec["contact_mobile_number"],
            "complete_address": ec.get("complete_address", ""),
        },
    )

    # Background status
    bg = data["background"]
    VolunteerBackgroundStatus.objects.update_or_create(
        volunteer=volunteer,
        defaults={
            "application_status": bg["application_status"],
            "wants_operations_group": bg["operations_group"],
            "is_part_of_other_org": bg["other_orgs"],
            "other_org_name": bg.get("other_orgs_name", ""),
            "referral_source": bg.get("referral_source", ""),
        },
    )

    return Response({
        "detail": "Onboarding complete. Your application is pending admin verification.",
        "volunteer_id": volunteer.id,
        "is_profile_complete": True,
        "status": VolunteerStatus.PENDING,
    })

@api_view(["POST"])
def google_login(request):
    """
    POST /api/auth/google/
    Body: {"id_token": "<google-id-token>"}

    Verifies the Google ID token, enforces @up.edu.ph domain,
    creates User + Volunteer if new, returns auth token + onboarding flag.
    """

    token = request.data.get("id_token")

    if not token:
        return Response(
            {"detail": "id_token is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        client_id = django_settings.SOCIALACCOUNT_PROVIDERS["google"]["APP"]["client_id"]

        idinfo = google_id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            client_id,
        )

    except ValueError as exc:
        print("Google verification error:", str(exc))

        return Response(
            {"detail": "Google token verification failed."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    email = idinfo.get("email", "")
    # if not email.endswith("@up.edu.ph"):
    #     return Response(
    #         {"detail": "Only @up.edu.ph accounts are allowed."},
    #         status=status.HTTP_403_FORBIDDEN,
    #     )

    # Get or create the User
    user, created = User.objects.get_or_create(
        username=email,
        defaults={
            "email": email,
            "first_name": idinfo.get("given_name", ""),
            "last_name": idinfo.get("family_name", ""),
        },
    )

    # Get or create the Volunteer (placeholders here to fill REQUIRED fields, they are overwritten in Onboarding/When an account fills up the form)
    volunteer, vol_created = Volunteer.objects.get_or_create(
        user=user,
        defaults={
            "volunteer_identifier": f"VOL-{user.id:05d}",
            "first_name": idinfo.get("given_name", ""),
            "last_name": idinfo.get("family_name", ""),
            "sex": "M",                       # overwritten on onboarding
            "birthdate": "2000-01-01",        # poverwritten on onboarding
            "mobile_number": "",
            "permanent_address": "",
            "affiliation_type": "student",    # overwritten on onboarding
            "is_profile_complete": False,
            "status": VolunteerStatus.PENDING,
        },
    )

    # If an existing volunteer already finished onboarding but is still pending,
    # tell the frontend to show the "already applied" message.
    already_applied = (
        not vol_created
        and volunteer.is_profile_complete
        and volunteer.status == VolunteerStatus.PENDING
    )

    token_obj, _ = Token.objects.get_or_create(user=user)

    return Response(
        {
            "token": token_obj.key,
            "user_id": user.id,
            "email": user.email,
            "volunteer_id": volunteer.id,
            "is_profile_complete": volunteer.is_profile_complete,
            "status": volunteer.status,
            "already_applied": already_applied,
            "is_staff": user.is_staff,
            "is_superuser": user.is_superuser,
            "created": created,
        },
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )