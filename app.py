from flask import Flask, render_template, request
from model import rank_listings

app = Flask(__name__)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/recommend", methods=["POST"])
def recommend():
    user_prefs = {
        "max_budget": float(request.form["max_budget"]),
        "num_people": int(request.form["num_people"]),
        "latest_start_month": int(request.form["latest_start_month"]),
        "latest_start_year": int(request.form["latest_start_year"]),

        "beds_required": "beds_required" in request.form,
        "desired_beds": int(request.form.get("desired_beds", 0)),

        "baths_required": "baths_required" in request.form,
        "desired_baths": float(request.form.get("desired_baths", 0)),

        "cost_importance": int(request.form["cost_importance"]),
        "distance_importance": int(request.form["distance_importance"]),
        "utilities_importance": int(request.form["utilities_importance"]),
        "size_importance": int(request.form["size_importance"]),
        "reserved_parking_importance": int(request.form["reserved_parking_importance"]),
        "in_unit_laundry_importance": int(request.form["in_unit_laundry_importance"]),
        "dishwasher_importance": int(request.form["dishwasher_importance"]),
        "hardwood_floors_importance": int(request.form["hardwood_floors_importance"]),
        "furnished_importance": int(request.form["furnished_importance"]),
        "pets_importance": int(request.form["pets_importance"]),
    }

    listings = rank_listings(user_prefs)
    return render_template("results.html", listings=listings)

if __name__ == "__main__":
    app.run(debug=True)