from sqlalchemy import String, Integer, Numeric, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base
from models.base import TimestampMixin


class LandBuildingInformation(Base, TimestampMixin):
    __tablename__ = "land_building_information"

    id: Mapped[int] = mapped_column(primary_key=True)


    property_uid: Mapped[str] = mapped_column(
    ForeignKey("propertytax.parcel_master.property_uid"),
   nullable=True,
    index=True
)


    plot_area: Mapped[float] = mapped_column(
        Numeric(12, 2),
       nullable=True
    )
    
    plinth_area: Mapped[str | None] = mapped_column(
            String(100),
            nullable=True
        )
    
    
    year_of_construction: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )
    
    building_age: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )
    
    total_builtup_area: Mapped[float] = mapped_column(
        Numeric(12, 2),
        nullable=True
    )

    parcel = relationship(
        "ParcelMaster",
        back_populates="land_building_information"
    )
