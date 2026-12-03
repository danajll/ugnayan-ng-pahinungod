from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import (
    Program, Subject, Volunteer, VolunteerStatus, AffiliationType,
    Event, EventStatus, EventLiveStatus, ParticipationStatus, EventParticipation,
    StudentProfile, FacultyProfile, StaffProfile, AlumniProfile,
    EmergencyContact, VolunteerAddress, VolunteerContact, VolunteerBackground,
    VolunteerBackgroundStatus, ApplicationStatus, YesNo, YesNoNA,
)

class Command(BaseCommand):
    help = "Clear database (except admin) and seed with test volunteers and events"

    def add_arguments(self, parser):
        parser.add_argument(
            '--noinput',
            action='store_true',
            help='Skip confirmation prompt',
        )

    def handle(self, *args, **options):
        if not options['noinput']:
            confirm = input("This will DELETE all data except admin user. Continue? [y/N]: ")
            if confirm.lower() != 'y':
                self.stdout.write("Cancelled.")
                return

        self.stdout.write("Clearing database...")
        self.clear_database()

        self.stdout.write("Seeding programs and subjects...")
        self.seed_lookups()

        self.stdout.write("Creating volunteers...")
        volunteers = self.create_volunteers()

        self.stdout.write("Creating events...")
        self.create_events(volunteers)

        self.stdout.write(self.style.SUCCESS("Database seeded successfully!"))

    def clear_database(self):
        # Delete all except admin user (first superuser)
        admin_user = User.objects.filter(is_superuser=True).first()
        if admin_user:
            User.objects.exclude(id=admin_user.id).delete()
        else:
            User.objects.all().delete()
        self.stdout.write("  Cleared all users except admin")

    def seed_lookups(self):
        programs_data = [
            ("AFFIRMATIVE_ACTION_PROGRAM", "Affirmative Action Program"),
            ("DISASTER_RISK_REDUCTION", "Disaster Risk Reduction Related Program"),
            ("TUTORIAL_SERVICE_PROGRAM", "Tutorial Service Program"),
            ("UP_BARMM_MBHTE_MOU", "Programs under the UP BARMM-MBHTE MOU"),
            ("TEACHER_DEVELOPMENT_PROGRAM", "Teacher Development Program"),
            ("UGNAYAN_NG_PAHINUNGOD_ONLINE", "Ugnayan ng Pahinungod Online Program"),
            ("ENVIRONMENTAL_AWARENESS_PROGRAM", "Environmental Awareness Program"),
        ]
        for code, name in programs_data:
            Program.objects.update_or_create(code=code, defaults={"name": name})

        subjects_data = [
            ("READING_COMP_FILIPINO", "Reading Comprehension Filipino"),
            ("LANG_PROF_FILIPINO", "Language Proficiency Filipino"),
            ("MATH", "Mathematics"),
            ("READING_COMP_ENGLISH", "Reading Comprehension English"),
            ("LANG_PROF_ENGLISH", "Language Proficiency English"),
        ]
        for code, name in subjects_data:
            Subject.objects.update_or_create(code=code, defaults={"name": name})

    def create_volunteers(self):
        # Volunteer data: (first, middle, last, nickname, affiliation, birthdate, sex, mobile)
        volunteers_data = [
            ("Nas", "John", "Lumapas", "Nas", AffiliationType.STUDENT, "2003-05-15", "M", "09171234567"),
            ("Dana", "Jill", "Santiago", "Dana", AffiliationType.STUDENT, "2002-08-22", "F", "09172345678"),
            ("Ed", "Ian", "Baguio", "Ed", AffiliationType.FACULTY, "1985-03-10", "M", "09173456789"),
            ("Juan", "Dela", "Cruz", "Juan", AffiliationType.STAFF, "1980-11-30", "M", "09174567890"),
            ("Maria", "Santa", "Clara", "Maria", AffiliationType.ALUMNI, "1995-01-25", "F", "09175678901"),
        ]

        created_volunteers = []
        programs = list(Program.objects.all())
        subjects = list(Subject.objects.all())

        for i, (first, middle, last, nickname, affiliation, birthdate, sex, mobile) in enumerate(volunteers_data):
            username = f"{first.lower()}{last.lower()}{i+1}"
            email = f"{username}@up.edu.ph"
            
            user = User.objects.create_user(
                username=username,
                email=email,
                password="testpass123",
                first_name=first,
                last_name=last,
            )

            volunteer = Volunteer.objects.create(
                user=user,
                volunteer_identifier=f"VOL-2024-{i+1:04d}",
                first_name=first,
                middle_name=middle,
                last_name=last,
                nickname=nickname,
                sex=sex,
                birthdate=birthdate,
                mobile_number=mobile,
                facebook_link=f"https://facebook.com/{username}",
                hobbies="Reading, volunteering, hiking",
                affiliated_organizations="UP Student Org",
                permanent_address="Quezon City, Metro Manila",
                up_address="UP Diliman, Quezon City",
                senior_high_school="UP High School",
                affiliation_type=affiliation,
                status=VolunteerStatus.ACTIVE,
                is_profile_complete=True,
                onboarding_completed_at=timezone.now(),
            )

            # Add programs (assign 1-2 programs)
            volunteer.programs.set(programs[:2])

            # Create profile based on affiliation
            if affiliation == AffiliationType.STUDENT:
                StudentProfile.objects.create(
                    volunteer=volunteer,
                    student_number=f"2024-{10000+i}",
                    course="BS Computer Science",
                    bachelor_degree="BS Computer Science",
                    first_to_college=YesNo.NO,
                    first_to_graduate=YesNoNA.NO,
                    first_in_up=YesNo.YES,
                )
            elif affiliation == AffiliationType.FACULTY:
                FacultyProfile.objects.create(
                    volunteer=volunteer,
                    employee_id=f"EMP-FAC-{1000+i}",
                    department="Department of Computer Science",
                )
            elif affiliation == AffiliationType.STAFF:
                StaffProfile.objects.create(
                    volunteer=volunteer,
                    employee_id=f"EMP-STF-{1000+i}",
                    office="Office of Student Affairs",
                )
            elif affiliation == AffiliationType.ALUMNI:
                AlumniProfile.objects.create(
                    volunteer=volunteer,
                    degree_obtained="BS Computer Science",
                    year_graduated=2018,
                )

            # Create related objects
            EmergencyContact.objects.create(
                volunteer=volunteer,
                contact_name=f"Emergency Contact for {first} {last}",
                relationship="Parent" if affiliation == AffiliationType.STUDENT else "Spouse",
                contact_mobile_number="09181234567",
                complete_address="Quezon City, Metro Manila",
            )

            VolunteerAddress.objects.create(
                volunteer=volunteer,
                street_address="123 Sample Street",
                city="Quezon City",
            )

            VolunteerContact.objects.create(
                volunteer=volunteer,
                phone_number=mobile,
            )

            VolunteerBackground.objects.create(
                volunteer=volunteer,
                skills="Python, Django, Teaching, Project Management",
            )

            VolunteerBackgroundStatus.objects.create(
                volunteer=volunteer,
                application_status=ApplicationStatus.FIRST_TIME,
                wants_operations_group=YesNo.YES,
                is_part_of_other_org=YesNo.NO,
                referral_source="UP Pahinungod Website",
            )

            created_volunteers.append(volunteer)
            self.stdout.write(f"  Created {volunteer.full_name} ({affiliation.label})")

        return created_volunteers

    def create_events(self, volunteers):
        programs = list(Program.objects.all())
        now = timezone.now()

        events_data = [
            # Concluded events (past)
            {
                "name": "Medical Mission in Barangay San Jose",
                "description": "Free medical check-ups and medicine distribution for underserved community.",
                "start_datetime": now - timedelta(days=30),
                "end_datetime": now - timedelta(days=30, hours=-4),
                "location": "Barangay San Jose, Davao City",
                "city": "Davao City",
                "program": programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 20,
                "prerequisites": ["First Aid Certification", "Medical Background Preferred"],
            },
            {
                "name": "Tutorial Session: Mathematics for Grade 7",
                "description": "Weekly tutorial sessions for Grade 7 students struggling with Mathematics.",
                "start_datetime": now - timedelta(days=15),
                "end_datetime": now - timedelta(days=15, hours=-3),
                "location": "UP Mindanao Campus, Davao City",
                "city": "Davao City",
                "program": programs[2] if len(programs) > 2 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 15,
                "prerequisites": ["Math Proficiency"],
            },
            # Happening in 3 days
            {
                "name": "Environmental Clean-up Drive",
                "description": "Coastal clean-up and tree planting activity.",
                "start_datetime": now + timedelta(days=3),
                "end_datetime": now + timedelta(days=3, hours=5),
                "location": "Times Beach, Davao City",
                "city": "Davao City",
                "program": programs[6] if len(programs) > 6 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 30,
                "prerequisites": ["Physical Fitness", "Gloves and Trash Bags Provided"],
            },
            # Happening in 1 week
            {
                "name": "Disaster Risk Reduction Workshop",
                "description": "Community-based disaster preparedness training and simulation.",
                "start_datetime": now + timedelta(weeks=1),
                "end_datetime": now + timedelta(weeks=1, hours=6),
                "location": "Municipal Hall, Tagum City",
                "city": "Tagum City",
                "program": programs[1] if len(programs) > 1 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 25,
                "prerequisites": ["Basic DRR Knowledge"],
            },
            # Happening in 1 month
            {
                "name": "Teacher Development Seminar",
                "description": "Professional development workshop for public school teachers.",
                "start_datetime": now + timedelta(days=30),
                "end_datetime": now + timedelta(days=30, hours=8),
                "location": "DepEd Regional Office, Davao City",
                "city": "Davao City",
                "program": programs[4] if len(programs) > 4 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 40,
                "prerequisites": ["Teaching Experience"],
            },
            # Happening in 2+ months
            {
                "name": "Ugnayan ng Pahinungod Online Summit 2025",
                "description": "Annual summit for volunteers and partners featuring best practices and networking.",
                "start_datetime": now + timedelta(days=75),
                "end_datetime": now + timedelta(days=77),
                "location": "Online (Zoom) / UP Diliman",
                "city": "Quezon City",
                "program": programs[5] if len(programs) > 5 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 100,
                "prerequisites": ["Active Volunteer Status"],
            },
            # Additional event - Happening in 2 months
            {
                "name": "Literacy Program: Reading Camp for Kids",
                "description": "Fun reading activities and storytelling for children ages 6-10.",
                "start_datetime": now + timedelta(days=60),
                "end_datetime": now + timedelta(days=60, hours=4),
                "location": "Public Library, General Santos City",
                "city": "General Santos City",
                "program": programs[2] if len(programs) > 2 else programs[0] if programs else None,
                "status": EventStatus.PUBLISHED,
                "quota": 20,
                "prerequisites": ["Experience with Children", "Storytelling Skills"],
            },
        ]

        created_events = []
        for event_data in events_data:
            event = Event.objects.create(**event_data)
            created_events.append(event)
            self.stdout.write(f"  Created event: {event.name} ({event.start_datetime.date()}) - {event.get_live_status_display()}")

        # Register volunteers for some events
        self.stdout.write("Registering volunteers for events...")
        for i, volunteer in enumerate(volunteers):
            # Each volunteer joins 2-3 events
            events_to_join = created_events[i:i+3] if i+3 <= len(created_events) else created_events[i:] + created_events[:3-(len(created_events)-i)]
            for event in events_to_join:
                if event.quota > 0:
                    EventParticipation.objects.get_or_create(
                        volunteer=volunteer,
                        event=event,
                        defaults={
                            "status": ParticipationStatus.REGISTERED,
                            "hours_rendered": 0,
                        }
                    )
                    event.quota = max(0, event.quota - 1)
                    event.save()
                    self.stdout.write(f"  {volunteer.full_name} registered for {event.name}")

        # Update live_status for all events
        for event in Event.objects.all():
            event.save()  # Triggers compute_live_status

        return created_events