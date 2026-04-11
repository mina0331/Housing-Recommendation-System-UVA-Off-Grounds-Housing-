from enum import Enum

class House:
    def __init__(self, **kwargs):
        self.property_name = kwargs.get("property_name", None)
        self.address =  kwargs.get("address", None)
        self.landlord = kwargs.get("landlord", None)
        self.housing_type = HousingType.parse_housing_type(kwargs.get("housing_type", None))
        self.rent = float(kwargs.get("rent")) if kwargs.get("rent") else None
        self.numberofbedrooms = kwargs.get("numberofbedrooms", None)
        self.numberofbathrooms = kwargs.get("numberofbathrooms", None)
        self.square_footage = kwargs.get("square_footage", None)
        self.dist_to_uva_miles = kwargs.get("dist_to_uva_miles", None)
        self.max_occupants = kwargs.get("max_occupants", None)
        self.promotion = kwargs.get("promotion", None)
        self.avaliable = kwargs.get("avaliable", None)



    def get_info(self):
        return f"House Name: {self.property_name}, Address: {self.address}"

class HousingType(Enum):
    APARTMENT = "Apartment"
    TOWNHOME = "Townhome"
    CONDO = "Condo"
    HOUSE = "House"
    DUPLEX = "Duplex"

    @staticmethod
    def parse_housing_type(text):
        text = text.lower()
        if "apartment" in text:
            return HousingType.APARTMENT
        elif "townhome" in text or "townhouse" in text:
            return HousingType.TOWNHOME
        elif "condo" in text:
            return HousingType.CONDO
        elif "house" in text:
            return HousingType.HOUSE
        elif "duplex" in text:
            return HousingType.DUPLEX
        else:
            return None

class ParkingType(Enum):
    STREET = "Street"
    GARAGE = "Garage"
    LOT = "Lot"
    RESERVED = "Reserved"
    NONE = "None"

@staticmethod
def extract_parking(text):
    text = text.lower()
    if "street parking" in text:
        return ParkingType.STREET
    elif "garage parking" in text:
        return ParkingType.GARAGE
    elif "lot parking" in text:
        return ParkingType.LOT
    elif "no parking" in text or "parking not available" in text:
        return ParkingType.NONE
    elif "reserved parking" in text:
        return ParkingType.RESERVED
    else:
        return None


class Amenity(Enum):
    POOL = "Pool"
    GYM = "Gym"
    LAUNDRY = "Laundry"
    PET_FRIENDLY = "Pet Friendly"
    PARKING = "Parking"
    AIR_CONDITIONING = "Air Conditioning"
    GARBAGE_DISPOSAL = "Garbage Disposal"
    FURNISHED = "Furnished"
    BALCONY = "Balcony"
    OUTDOOR_SPACE = "Outdoor Space"
    WALKING_JOGGING_TRAILS = "Walking/Jogging Trails"
    BBQ_AREA = "BBQ Area"
    CLUBROOM = "Clubroom"
    KITCHEN_ISLAND = "Kitchen Island"
    PACKAGE_ROOM = "Package Room"
    WASHER_DRYER_IN_UNIT = "Washer/Dryer in Unit"
    LAUNDRY_ON_SITE = "Laundry On-Site"
    LAMINATE_FLOORS = "Laminate Floors"
    HARDWOOD_FLOORS = "Hardwood Floors"
    PLAYGROUND = "Playground"
    BAR_PARK = "Bar Park"
    BIKE_STORAGE = "Bike Storage"
    WALK_IN_CLOSET = "Walk-in Closet"
    CONCIERAGE = "Concierge"
    VALET_TRASH = "Valet Trash"
    CARPET = "Carpet"
    INTERNET_INCLUDED = "Internet Included"
    CABLE_INCLUDED = "Cable Included"
    SMART_HOME_FEATURES = "Smart Home Features"
    