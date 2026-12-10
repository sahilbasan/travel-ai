"""Offline place database: canonical name, lat, lon, country code, aliases.
Resolving a name here is instant and never wrong-by-continent, so distances stay sane
even when the live geocoder is unreachable."""

# (name, lat, lon, country, [aliases])
_PLACES = [
    # --- Karnataka / Goa / Maharashtra (west coast corridor)
    ("Belgaum", 15.8497, 74.4977, "IN", ["belagavi", "belgavi"]),
    ("Goa", 15.4909, 73.8278, "IN", ["panaji", "panjim", "north goa", "south goa"]),
    ("Margao", 15.2832, 73.9862, "IN", ["madgaon", "madgao"]),
    ("Calangute", 15.5440, 73.7553, "IN", ["baga", "candolim"]),
    ("Palolem", 15.0100, 74.0232, "IN", []),
    ("Bengaluru", 12.9716, 77.5946, "IN", ["bangalore", "blr"]),
    ("Mysuru", 12.2958, 76.6394, "IN", ["mysore"]),
    ("Hubballi", 15.3647, 75.1240, "IN", ["hubli", "hubli dharwad"]),
    ("Dharwad", 15.4589, 75.0078, "IN", []),
    ("Mangaluru", 12.9141, 74.8560, "IN", ["mangalore"]),
    ("Udupi", 13.3409, 74.7421, "IN", []),
    ("Gokarna", 14.5479, 74.3188, "IN", []),
    ("Karwar", 14.8137, 74.1290, "IN", []),
    ("Hampi", 15.3350, 76.4600, "IN", []),
    ("Coorg", 12.4244, 75.7382, "IN", ["kodagu", "madikeri"]),
    ("Chikmagalur", 13.3161, 75.7720, "IN", ["chikkamagaluru"]),
    ("Kolhapur", 16.7050, 74.2433, "IN", []),
    ("Sawantwadi", 15.9040, 73.8210, "IN", []),
    ("Pune", 18.5204, 73.8567, "IN", ["poona"]),
    ("Mumbai", 19.0760, 72.8777, "IN", ["bombay"]),
    ("Nashik", 19.9975, 73.7898, "IN", ["nasik"]),
    ("Lonavala", 18.7546, 73.4062, "IN", ["lonavla"]),
    ("Mahabaleshwar", 17.9237, 73.6586, "IN", []),
    ("Aurangabad", 19.8762, 75.3433, "IN", ["sambhajinagar"]),
    ("Nagpur", 21.1458, 79.0882, "IN", []),
    ("Ahmedabad", 23.0225, 72.5714, "IN", []),
    ("Surat", 21.1702, 72.8311, "IN", []),
    # --- South
    ("Chennai", 13.0827, 80.2707, "IN", ["madras"]),
    ("Hyderabad", 17.3850, 78.4867, "IN", ["hyd"]),
    ("Visakhapatnam", 17.6868, 83.2185, "IN", ["vizag"]),
    ("Vijayawada", 16.5062, 80.6480, "IN", []),
    ("Tirupati", 13.6288, 79.4192, "IN", []),
    ("Coimbatore", 11.0168, 76.9558, "IN", ["kovai"]),
    ("Madurai", 9.9252, 78.1198, "IN", []),
    ("Pondicherry", 11.9416, 79.8083, "IN", ["puducherry", "pondy"]),
    ("Kochi", 9.9312, 76.2673, "IN", ["cochin", "ernakulam"]),
    ("Thiruvananthapuram", 8.5241, 76.9366, "IN", ["trivandrum"]),
    ("Kozhikode", 11.2588, 75.7804, "IN", ["calicut"]),
    ("Munnar", 10.0889, 77.0595, "IN", []),
    ("Alleppey", 9.4981, 76.3388, "IN", ["alappuzha"]),
    ("Ooty", 11.4102, 76.6950, "IN", ["udhagamandalam", "ootacamund"]),
    ("Kodaikanal", 10.2381, 77.4892, "IN", ["kodai"]),
    # --- North / Himalaya
    ("Delhi", 28.6139, 77.2090, "IN", ["new delhi", "ncr"]),
    ("Jaipur", 26.9124, 75.7873, "IN", ["pink city"]),
    ("Udaipur", 24.5854, 73.7125, "IN", []),
    ("Jodhpur", 26.2389, 73.0243, "IN", []),
    ("Jaisalmer", 26.9157, 70.9083, "IN", []),
    ("Pushkar", 26.4899, 74.5511, "IN", []),
    ("Agra", 27.1767, 78.0081, "IN", []),
    ("Lucknow", 26.8467, 80.9462, "IN", []),
    ("Varanasi", 25.3176, 82.9739, "IN", ["banaras", "benares", "kashi"]),
    ("Amritsar", 31.6340, 74.8723, "IN", []),
    ("Chandigarh", 30.7333, 76.7794, "IN", []),
    ("Shimla", 31.1048, 77.1734, "IN", []),
    ("Manali", 32.2396, 77.1887, "IN", []),
    ("Kasol", 32.0100, 77.3150, "IN", []),
    ("Dharamshala", 32.2190, 76.3234, "IN", ["mcleodganj", "mcleod ganj", "dharamsala"]),
    ("Dehradun", 30.3165, 78.0322, "IN", []),
    ("Rishikesh", 30.0869, 78.2676, "IN", []),
    ("Haridwar", 29.9457, 78.1642, "IN", []),
    ("Leh", 34.1526, 77.5771, "IN", ["ladakh"]),
    ("Srinagar", 34.0837, 74.7973, "IN", ["kashmir"]),
    # --- East / North-east / Islands
    ("Kolkata", 22.5726, 88.3639, "IN", ["calcutta"]),
    ("Patna", 25.5941, 85.1376, "IN", []),
    ("Bhubaneswar", 20.2961, 85.8245, "IN", []),
    ("Puri", 19.8135, 85.8312, "IN", []),
    ("Darjeeling", 27.0410, 88.2663, "IN", []),
    ("Gangtok", 27.3389, 88.6065, "IN", ["sikkim"]),
    ("Guwahati", 26.1445, 91.7362, "IN", []),
    ("Shillong", 25.5788, 91.8933, "IN", ["meghalaya"]),
    ("Port Blair", 11.6234, 92.7265, "IN", ["andaman", "andamans"]),
    ("Indore", 22.7196, 75.8577, "IN", []),
    ("Bhopal", 23.2599, 77.4126, "IN", []),
    ("Raipur", 21.2514, 81.6296, "IN", []),
    ("Ranchi", 23.3441, 85.3096, "IN", []),
    # --- International
    ("Bali", -8.4095, 115.1889, "ID", ["denpasar", "ubud", "kuta", "seminyak", "canggu"]),
    ("Jakarta", -6.2088, 106.8456, "ID", []),
    ("Surabaya", -7.2575, 112.7521, "ID", []),
    ("Yogyakarta", -7.7956, 110.3695, "ID", ["jogja", "yogya"]),
    ("Banyuwangi", -8.2192, 114.3691, "ID", []),
    ("Singapore", 1.3521, 103.8198, "SG", []),
    ("Kuala Lumpur", 3.1390, 101.6869, "MY", ["kl"]),
    ("Bangkok", 13.7563, 100.5018, "TH", []),
    ("Phuket", 7.8804, 98.3923, "TH", []),
    ("Dubai", 25.2048, 55.2708, "AE", []),
    ("Colombo", 6.9271, 79.8612, "LK", ["sri lanka"]),
    ("Kathmandu", 27.7172, 85.3240, "NP", ["nepal"]),
    ("Male", 4.1755, 73.5093, "MV", ["maldives"]),
    ("Hanoi", 21.0278, 105.8342, "VN", []),
    ("Ho Chi Minh City", 10.8231, 106.6297, "VN", ["saigon"]),
    ("Tokyo", 35.6762, 139.6503, "JP", []),
    ("London", 51.5074, -0.1278, "GB", []),
    ("Paris", 48.8566, 2.3522, "FR", []),
    ("New York", 40.7128, -74.0060, "US", ["nyc"]),
]

# lookup key (lowercase) -> (lat, lon, canonical name, country)
KNOWN_PLACES: dict = {}
for _name, _lat, _lon, _cc, _aliases in _PLACES:
    for _key in [_name.lower(), *_aliases]:
        KNOWN_PLACES[_key] = (_lat, _lon, _name, _cc)

# Popular origin cities offered as tappable answers. Nearest/most-used first.
POPULAR_ORIGINS = {
    "goa": ["Mumbai", "Pune", "Bengaluru", "Hyderabad", "Delhi", "Belgaum"],
    "bali": ["Bengaluru", "Mumbai", "Delhi", "Chennai", "Hyderabad", "Singapore"],
    "default": ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"],
}
POPULAR_DESTINATIONS = ["Goa", "Manali", "Jaipur", "Munnar", "Ladakh", "Bali"]

# Typical road distances (km) for well-known corridors, used when no routing service is reachable.
# Keys are sorted lowercase canonical names. Approximate, flagged as estimates in the UI.
ROAD_KM = {
    ("belgaum", "goa"): 150, ("bengaluru", "goa"): 560, ("goa", "mumbai"): 590, ("goa", "pune"): 450,
    ("goa", "hyderabad"): 650, ("delhi", "goa"): 1900, ("goa", "hubballi"): 190, ("goa", "mangaluru"): 360,
    ("bengaluru", "mysuru"): 145, ("mumbai", "pune"): 150, ("delhi", "jaipur"): 280, ("delhi", "manali"): 530,
    ("bengaluru", "chennai"): 345, ("bengaluru", "hyderabad"): 570, ("bengaluru", "munnar"): 480,
    ("kochi", "munnar"): 130, ("mysuru", "munnar"): 340, ("belgaum", "pune"): 330, ("belgaum", "bengaluru"): 510,
    ("belgaum", "mumbai"): 520, ("belgaum", "hubballi"): 100, ("chennai", "pondicherry"): 150,
    ("bengaluru", "ooty"): 275, ("delhi", "agra"): 230, ("jaipur", "udaipur"): 395,
}


def lookup(name: str):
    """Return (lat, lon, canonical, country) or None."""
    key = " ".join(name.lower().replace(",", " ").split())
    for suffix in (" city", " india"):
        if key.endswith(suffix) and key[: -len(suffix)] in KNOWN_PLACES:
            key = key[: -len(suffix)]
    return KNOWN_PLACES.get(key)


def road_km_override(a: str, b: str):
    return ROAD_KM.get(tuple(sorted((a.lower(), b.lower()))))
