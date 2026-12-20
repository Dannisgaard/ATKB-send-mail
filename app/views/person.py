from flask import flash, redirect, url_for
from flask import Blueprint, render_template, request
from app.models import db, Person

person_blueprint = Blueprint("person", __name__)


def _person_form_values():
    """Read the person form and normalise it. Returns (values, error)."""
    values = {
        "first_name": request.form.get("firstName", "").strip(),
        "last_name": request.form.get("lastName", "").strip(),
        "email": request.form.get("email", "").strip() or None,
        "phone": request.form.get("phone", "").strip() or None,
    }
    phone = values["phone"]
    if phone and len(phone) == 8:
        phone = "45" + phone
    if phone and len(phone) < 8:
        return values, "Fejl i telefonnummer!"
    values["phone"] = phone
    return values, None


def _find_duplicate(values, person_id=None):
    """Return an error message if another person already has the email or phone."""
    others = Person.query
    if person_id is not None:
        others = others.filter(Person.person_id != person_id)
    if values["email"] and others.filter(Person.person_email == values["email"]).first():
        return "Der findes allerede en person med den email!"
    if values["phone"] and others.filter(Person.person_phone == values["phone"]).first():
        return "Der findes allerede en person med det telefonnummer!"
    return None


@person_blueprint.route("/", methods=["GET"])
def person():
    all_persons = Person.query.all()
    return render_template("person.html", persons=all_persons)


@person_blueprint.route("/", methods=["POST"])
def createPerson():
    values, error = _person_form_values()
    if error is None:
        error = _find_duplicate(values)
    if error is not None:
        flash(error)
        return redirect(url_for("person.person"))

    newPerson = Person(
        person_fistName=values["first_name"],
        person_lastName=values["last_name"],
        person_email=values["email"],
        person_phone=values["phone"],
    )
    db.session.add(newPerson)
    db.session.commit()
    flash("Personen " + values["first_name"] + " er nu oprettet!")
    all_persons = Person.query.all()
    return render_template("person.html", persons=all_persons)


@person_blueprint.route("/<int:person_id>/edit", methods=["GET"])
def edit_person(person_id):
    person_to_edit = Person.query.get_or_404(person_id)
    values = {
        "first_name": person_to_edit.person_fistName or "",
        "last_name": person_to_edit.person_lastName or "",
        "email": person_to_edit.person_email or "",
        "phone": person_to_edit.person_phone or "",
    }
    return render_template("person_edit.html", person=person_to_edit, values=values)


@person_blueprint.route("/<int:person_id>/edit", methods=["POST"])
def update_person(person_id):
    person_to_edit = Person.query.get_or_404(person_id)
    values, error = _person_form_values()
    if error is None:
        error = _find_duplicate(values, person_id)
    if error is not None:
        flash(error)
        return render_template("person_edit.html", person=person_to_edit, values=values)

    person_to_edit.person_fistName = values["first_name"]
    person_to_edit.person_lastName = values["last_name"]
    person_to_edit.person_email = values["email"]
    person_to_edit.person_phone = values["phone"]
    db.session.commit()
    flash("Personen " + values["first_name"] + " er nu opdateret!")
    return redirect(url_for("person.person"))


@person_blueprint.route("/<id>", methods=["POST"])
def deletePerson(id):
    error = None
    person_to_delete = Person.query.filter_by(person_id=id).first()
    if person_to_delete is not None:
        db.session.delete(person_to_delete)
        db.session.commit()
        flash("Personen " + person_to_delete.person_fistName + " er nu slettet!")
    all_persons = Person.query.all()
    return render_template("person.html", persons=all_persons)
