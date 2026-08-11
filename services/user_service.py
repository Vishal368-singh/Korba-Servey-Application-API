from models.user_auth import UserAuth
from schema.user_auth import UserCreate, UserSync
from utils.generate_id import generate_unique_id


class UserService:

    def __init__(self, db):
        self.db = db

    def create_user(self, request: UserCreate):
        
        # Check if the user already exists
        existing_user = (
            self.db.query(UserAuth)
            .filter(UserAuth.username == request.username)
            .first()
        )   
        
        # logic to handle existing user
        if existing_user:
            return {
                "message": "User already exists",
            }

        user = UserAuth(
            username=request.username,
            password=request.password,
            surveyor_name=request.surveyor_name,
            surveyor_name_hindi=request.surveyor_name_hindi,
            email=request.email,
            mobile=request.mobile,
            zone=request.zone,
            zone_hindi=request.zone_hindi,
            ward=request.ward,
            ward_hindi=request.ward_hindi,
            role=request.role,
            surveyor_id=generate_unique_id(
                db=self.db,
                model=UserAuth,
                field_name="user_id",
                size=8,
                prefix="SUR"
            ),
            user_id=generate_unique_id(
                db=self.db,
                model=UserAuth,
                field_name="user_id",
                size=8,
                prefix="USR"
            ),
            target=request.target,
            status="Inactive"
        )

        self.db.add(user)
        self.db.flush()

        # user.surveyor_id = generate_surveyor_id(user.id)
        

        self.db.commit()
        self.db.refresh(user)
        

        return {
            "username": user.username,
            "ward": user.ward,
            "zone": user.zone,
            "surveyor_name": user.surveyor_name,
            "surveyor_id": user.surveyor_id,
            "mobile": user.mobile,
            "email": user.email,
            "surveyor_name_hindi": user.surveyor_name_hindi,
            "zone_hindi": user.zone_hindi,
            "ward_hindi": user.ward_hindi,
            "target": user.target,
            "status": user.status
        }
    
    def sync_sqlite_user(self, request: UserSync):

        user = (
            self.db.query(UserAuth)
            .filter(UserAuth.username == request.username)
            .first()
        )

        if not user:
            user = UserAuth(
                username=request.username,
                password=request.password or "",
                surveyor_name=request.surveyor_name or "",
                email=request.email,
                mobile=request.mobile,
                zone=request.zone,
                zone_hindi=request.zone_hindi,
                ward=request.ward,
                ward_hindi=request.ward_hindi,
                role=request.role,
                surveyor_id=generate_unique_id(
                db=self.db,
                model=UserAuth,
                field_name="user_id",
                size=8,
                prefix="SUR"
            ),
                user_id=generate_unique_id(
                    db=self.db,
                    model=UserAuth,
                    field_name="user_id",
                    size=8,
                    prefix="USR"
                ),
                target=request.target,
                status="Inactive"
            )

            self.db.add(user)

        else:
            user.status = "Active"

        self._apply_sync_fields(user, request)

        self.db.commit()
        self.db.refresh(user)

        return self._serialize_user(user)

    def _apply_sync_fields(self, user: UserAuth, request: UserSync):
        update_fields = (
            "password",
            "ward",
            "zone",
            "surveyor_name",
            "surveyor_id",
            "mobile",
            "email",
            "access_token",
            "token_type",
            "refresh_token",
            "token_expiry",
            "last_login",
        )

        for field in update_fields:
            value = getattr(request, field)
            if value is not None:
                setattr(user, field, value)

        if request.is_logged_in is not None:
            user.is_logged_in = bool(request.is_logged_in)

    def _serialize_user(self, user: UserAuth):
        return {
            "id": user.id,
            "username": user.username,
            "ward": user.ward,
            "zone": user.zone,
            "surveyor_name": user.surveyor_name,
            "surveyor_id": user.surveyor_id,
            "mobile": user.mobile,
            "email": user.email,
            "access_token": user.access_token,
            "token_type": user.token_type,
            "refresh_token": user.refresh_token,
            "token_expiry": user.token_expiry,
            "is_logged_in": user.is_logged_in,
            "last_login": user.last_login,
        }


    def get_surveyor_list(self):
        
        surveyors = self.db.query(UserAuth).filter(UserAuth.role == "Surveyor").all()
        
        return [
    {
        "username": surveyor.username,
        "status": surveyor.status,
        "role": surveyor.role,
        "surveyor_name": surveyor.surveyor_name,
        "surveyor_id": surveyor.surveyor_id,
        "surveyor_name_hindi": surveyor.surveyor_name_hindi,
        "zone": surveyor.zone,
        "zone_hindi": surveyor.zone_hindi,
        "ward": surveyor.ward,
        "ward_hindi": surveyor.ward_hindi,
        "mobile": surveyor.mobile,
        "email": surveyor.email,
        "target": surveyor.target,
    }
    for surveyor in surveyors
]