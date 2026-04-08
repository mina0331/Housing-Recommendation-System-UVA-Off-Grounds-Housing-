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
        self.in_unit_laundry = kwargs.get("in_unit_laundry", None)
        self.pets = kwargs.get("pets", None)
        self.dishwasher = kwargs.get("dishwasher", None)
        self.hardwood_floors = kwargs.get("hardwood_floors", None)
        self.reserved_parking = kwargs.get("reserved_parking", None)
        self.parking_fee = kwargs.get("parking_fee", None)
        self.dist_to_uva_miles = kwargs.get("dist_to_uva_miles", None)
        self.utilities_included = kwargs.get("utilities_included", None)
        self.utilities_cost = kwargs.get("utilities_cost", None)
        self.internet_included = kwargs.get("internet_included", None)
        self.water_included = kwargs.get("water_included", None)
        self.sewer_included = kwargs.get("sewer_included", None)
        self.trash_included = kwargs.get("trash_included", None)
        self.electricity_included = kwargs.get("electricity_included", None)
        self.furnished = kwargs.get("furnished", None)
        self.max_occupants = kwargs.get("max_occupants", None)
        self.start_date = kwargs.get("start_date", None)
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

