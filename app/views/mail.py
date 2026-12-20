# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import os
import requests
import json
from flask import Blueprint, render_template, request
from flask import flash, redirect, url_for, send_from_directory, abort
from flask import jsonify, current_app
from app.models import db, Person, SmsTextMessage, MailTextMessage, Mail, Log
import threading
from flask import current_app as app
from werkzeug.utils import secure_filename
import time
from datetime import datetime as datetime1
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from email.utils import formataddr, formatdate, make_msgid
import re
import html as html_lib
import smtplib
import datetime

SENDER_NAME = "Allerup Thorup -kultur og beboerforening"


mail_blueprint = Blueprint("mail", __name__)
maillogtext_list = []
path_and_filename = ""
filename = ""
subject = ""


@mail_blueprint.route("/")
def home():
    return render_template("mail.html")


def _active_mailtext(mail_id):
    """Text of the mail text chosen for this mail type, or None if none is chosen."""
    mailtype = Mail.query.filter_by(mail_id=mail_id).first()
    if mailtype is None or mailtype.mailTextmessage_id is None:
        return None
    text = MailTextMessage.query.get(mailtype.mailTextmessage_id)
    return text.text if text is not None else None


def _active_smstext(mail_id):
    """Text of the SMS text chosen for this mail type, or None if none is chosen."""
    mailtype = Mail.query.filter_by(mail_id=mail_id).first()
    if mailtype is None or mailtype.smsTextmessage_id is None:
        return None
    text = SmsTextMessage.query.get(mailtype.smsTextmessage_id)
    return text.text if text is not None else None


@mail_blueprint.route("/fredagsbar", methods=["GET", "POST"])
def fredagsbar():
    mailtext = _active_mailtext(3)
    smstext = _active_smstext(3)
    if mailtext is None or smstext is None:
        # Nothing is sent until both texts are chosen.
        flash("Vælg først en fredagsbar mailtekst og en SMS-tekst under Vælg tekster.")
        return redirect(url_for("mail.tekster"))
    mailsenddate = time.strftime("%d-%m-%Y %H:%M")
    today = datetime1.today()
    friday = today + datetime.timedelta((4 - today.weekday()) % 7)
    friday_six_oclock = friday.replace(hour=6, minute=0)
    smssenddate = friday_six_oclock.strftime("%d-%m-%Y %H:%M")
    if request.method == "POST":
        all_fredagsbar = Person.query.filter(
            Person.mailslists.any(mail_name="fredagsbar")
        ).all()
        thread = threading.Thread(
            target=fredagsbar_worker,
            args=(
                mailtext,
                smstext,
                all_fredagsbar,
                db,
                current_app._get_current_object(),
                friday_six_oclock,
            ),
        )
        thread.start()
        return render_template("fredagsbarSending.html")

    return render_template(
        "fredagsbar.html",
        mailtext=mailtext,
        smstext=smstext,
        smssenddate=smssenddate,
        mailsenddate=mailsenddate,
    )


@mail_blueprint.route("/medlemmerpdf", methods=["GET", "POST"])
def medlemmerPDF():
    if request.method == "POST":
        global path_and_filename
        global filename
        # check if the post request has the file part
        if "file" not in request.files:
            flash("No file part")
            return redirect(request.url)
        file = request.files["file"]
        # if user does not select file, browser also
        # submit an empty part without filename
        if file.filename == "":
            flash("Der er ikke valgt en fil!")
            return redirect(request.url)
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            path_and_filename = os.path.join(
                app.root_path, app.config["UPLOAD_FOLDER"], filename
            )
            file.save(path_and_filename)

            mailtype_medlem = Mail.query.filter_by(mail_id=1).first()
            mailtext = (
                MailTextMessage.query.filter_by(
                    mailtextmessage_id=mailtype_medlem.mailTextmessage_id
                )
                .first()
                .text
            )

            return render_template(
                "medlemmerPdf.html", filename=filename, mailtext=mailtext
            )
    return render_template("medlemmerPdf.html")


@mail_blueprint.route("/medlemmer", methods=["GET", "POST"])
def medlemmer():
    if request.method == "GET":
        
        mailtype_medlem = Mail.query.filter_by(mail_id=1).first()
        mailtext = (
            MailTextMessage.query.filter_by(
                mailtextmessage_id=mailtype_medlem.mailTextmessage_id
            )
            .first()
            .text
        )

        return render_template(
            "medlemmer.html", mailtext=mailtext
        )
    return render_template("medlemmer.html")


@mail_blueprint.route("/tekster")
def tekster():
    all_mailtexts = MailTextMessage.query.all()
    all_smstexts = SmsTextMessage.query.all()

    return render_template(
        "tekster.html",
        sms_text_messages=all_smstexts,
        mail_text_messages=all_mailtexts,
    )


# The old pages are now part of tekster. Redirect so old bookmarks still work.
@mail_blueprint.route("/medlemstekster")
def medlemstekster():
    return redirect(url_for("mail.tekster"))


@mail_blueprint.route("/fredagsbartekster")
def fredagsbartekster():
    return redirect(url_for("mail.tekster"))


@mail_blueprint.route("/oprettekster")
def opret_tekster():
    return render_template("opret-tekster.html")


@mail_blueprint.route("/oprettekster/smstext", methods=["POST"])
def create_smstext():
    name = request.form["tekstName"]
    text = request.form["smstext"]

    newtext = SmsTextMessage(name=name, text=text)
    db.session.add(newtext)
    db.session.commit()
    flash("SMS tekst er nu oprettet!")
    return redirect(url_for("mail.opret_tekster"))


@mail_blueprint.route("/oprettekster/mailtext", methods=["POST"])
def create_mailtext():
    name = request.form["tekstName"]
    text = request.form["mailtext"]

    newtext = MailTextMessage(name=name, text=text)
    db.session.add(newtext)
    db.session.commit()
    flash("Mail tekst er nu oprettet!")
    return redirect(url_for("mail.opret_tekster"))


@mail_blueprint.route("/getfredagsbarmailtext/<id>")
def getfredagsbarmailtext(id):
    # save selecte text in DB
    mailtype = Mail.query.filter_by(mail_id=3).first()
    mailtype.mailTextmessage_id = id
    db.session.commit()
    return MailTextMessage.query.filter_by(mailtextmessage_id=id).first().text


@mail_blueprint.route("/getfredagsbarsmstext/<id>")
def getfredagsbarsmstext(id):
    # save selecte text in DB
    mailtype = Mail.query.filter_by(mail_id=3).first()
    mailtype.smsTextmessage_id = id
    db.session.commit()
    return SmsTextMessage.query.filter_by(smstextmessage_id=id).first().text


@mail_blueprint.route("/getmedlemsmailtext/<id>")
def getmedlemsmailtext(id):
    # save selecte text in DB
    mailtype = Mail.query.filter_by(mail_id=1).first()
    mailtype.mailTextmessage_id = id
    db.session.commit()
    return MailTextMessage.query.filter_by(mailtextmessage_id=id).first().text


@mail_blueprint.route("/edittext/mailtext", methods=["POST"])
def edit_mailtext():
    text = request.form["mailtext"]
    newtext = _text_from_form(MailTextMessage, "medlemsmailtekster")

    mailtype = Mail.query.filter_by(mail_id=1).first()
    mailtype.mailTextmessage_id = newtext.mailtextmessage_id
    newtext.text = text
    db.session.commit()
    flash("Mail tekst er nu opdateret!")
    return redirect(url_for("mail.tekster"))


@mail_blueprint.route("/edittext/fredagsbarmailtext", methods=["POST"])
def edit_fredagsbarmailtext():
    text = request.form["mailtext"]
    newtext = _text_from_form(MailTextMessage, "fredagsbarmailtekster")

    mailtype = Mail.query.filter_by(mail_id=3).first()
    mailtype.mailTextmessage_id = newtext.mailtextmessage_id
    newtext.text = text
    db.session.commit()
    flash("Fredagsbarmail tekst er nu opdateret!")
    return redirect(url_for("mail.tekster"))


@mail_blueprint.route("/edittext/fredagsbarsmstext", methods=["POST"])
def edit_fredagsbar_smstext():
    text = request.form["smstext"]
    newtext = _text_from_form(SmsTextMessage, "fredagsbarsmstekster")

    mailtype = Mail.query.filter_by(mail_id=3).first()
    mailtype.smsTextmessage_id = newtext.smstextmessage_id
    newtext.text = text
    db.session.commit()
    flash("Fredagsbar SMS tekst er nu opdateret!")
    return redirect(url_for("mail.tekster"))


def _text_from_form(model, field):
    """Return the text row whose primary key was selected in the form field."""
    text_id = request.form.get(field, type=int)
    if text_id is None:
        abort(400)
    return model.query.get_or_404(text_id)


def allowed_file(filename):
    ALLOWED_EXTENSIONS = app.config["ALLOWED_EXTENSIONS"]
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@mail_blueprint.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@mail_blueprint.route("/sendmail/medlemmer", methods=["POST"])
def sendmail_medlemmer():
    global subject, path_and_filename, filename
    subject = request.form["subject"]
    # Set the attachment on every send, so a PDF uploaded earlier is not
    # attached to later sends. Only the PDF send form posts "attachment".
    attachment = request.form.get("attachment", "")
    if attachment:
        attachment_name = secure_filename(attachment)
        attachment_path = os.path.join(
            app.root_path, app.config["UPLOAD_FOLDER"], attachment_name
        )
        if not os.path.isfile(attachment_path):
            flash("Den valgte PDF findes ikke!")
            return redirect(url_for("mail.medlemmerPDF"))
        filename = attachment_name
        path_and_filename = attachment_path
    else:
        filename = ""
        path_and_filename = ""
    if subject != "":
        flash("Der sendes nu mail til medlemmerne!")
        return redirect(url_for("mail.medlemmer_sending"))
    flash("Udfyld venligst emnefelt!")
    return redirect(url_for("mail.medlemmer"))


@mail_blueprint.route("/medlemmersending")
def medlemmer_sending():
    mailtype_medlem = Mail.query.filter_by(mail_id=1).first()
    mailtext = (
        MailTextMessage.query.filter_by(
            mailtextmessage_id=mailtype_medlem.mailTextmessage_id
        )
        .first()
        .text
    )
    all_members = Person.query.filter(Person.mailslists.any(mail_name="medlem")).all()
    thread = threading.Thread(
        target=members_worker,
        args=(mailtext, all_members, db, current_app._get_current_object()),
    )
    thread.start()
    return render_template("medlemmerSending.html")


def _sender_domain(me):
    return me.rsplit("@", 1)[-1]


def _html_to_text(html_body):
    """Plain-text version of an HTML body, for the text/plain part of a mail."""
    text = re.sub(r"(?i)<br\s*/?>", "\n", html_body)
    text = re.sub(r"(?i)</(p|h[1-6]|div)>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def _build_message(me, to, subject, html_body, attachment_path="", attachment_name=""):
    """A mail with both a text and an HTML part and standard headers.

    Spam filters score HTML-only mails, malformed Date and Message-ID headers,
    and the same Message-ID on many mails.
    """
    alternative = MIMEMultipart("alternative")
    alternative.attach(MIMEText(_html_to_text(html_body), "plain", "utf-8"))
    alternative.attach(MIMEText(html_body, "html", "utf-8"))

    if attachment_path:
        msg = MIMEMultipart("mixed")
        msg.attach(alternative)
        with open(attachment_path, "rb") as f:
            part = MIMEApplication(f.read(), _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=attachment_name)
        msg.attach(part)
    else:
        msg = alternative

    msg["Subject"] = subject
    msg["From"] = formataddr((SENDER_NAME, me))
    msg["To"] = to
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=_sender_domain(me))
    msg["List-Unsubscribe"] = "<mailto:{}?subject=Afmeld>".format(me)
    return msg


def _smtp_connect(app):
    me = app.config["ME"]
    s = smtplib.SMTP(
        app.config["SMTPHOST"], local_hostname=_sender_domain(me), timeout=60
    )
    s.ehlo()
    if app.config["TLS"] == "True":
        s.starttls()
        s.ehlo()
        s.login(app.config["SMTPUSER"] or "lars@dannisgaard.dk", app.config["SMTPPASS"])
    return s


def _smtp_send(app, conn, me, to, msg):
    """Send msg on conn, connecting or reconnecting as needed.

    Returns the connection to use for the next mail, so one connection
    serves the whole send instead of a new login per mail.
    """
    if conn is None:
        conn = _smtp_connect(app)
    try:
        conn.sendmail(me, to, msg.as_string())
    except smtplib.SMTPServerDisconnected:
        conn = _smtp_connect(app)
        conn.sendmail(me, to, msg.as_string())
    return conn


def _smtp_close(conn):
    if conn is not None:
        try:
            conn.quit()
        except (smtplib.SMTPException, OSError):
            pass


def members_worker(mailtext, all_members, db, app):
    print("Starter mail udsendelse\n")
    del maillogtext_list[:]
    me = app.config["ME"]
    time_str = time.strftime("%Y-%m-%d %H:%M:%S")
    conn = None

    with app.app_context():
        for member in all_members:
            if member.person_email is not None and member.person_email != "":
                print(member.person_email)
                print(member.person_fistName)
                html = (
                    """<html>
<body>
<font face="verdana">
<p>"""
                    + mailtext.replace("##navn##", member.person_fistName).replace(
                        "\n", "<br/>"
                    )
                    + """</p>
</font>
</body>
</html>
"""
                )
                msg = _build_message(
                    me,
                    member.person_email,
                    subject,
                    html,
                    path_and_filename,
                    filename,
                )

                # python -m smtpd -c DebuggingServer -n localhost:1025 for test
                if app.config["SMTPHOST"]:
                    conn = _smtp_send(app, conn, me, member.person_email, msg)

                maillogtext_list.append(
                    {
                        "time": time_str,
                        "sendto": member.person_fistName,
                        "email_adr": member.person_email,
                    }
                )
                message = (
                    "Sendt mail til: "
                    + member.person_fistName
                    + " ("
                    + member.person_email
                    + ")"
                )
                newlog = Log(time=time_str, message=message)
                db.session.add(newlog)
                db.session.commit()
                time.sleep(float(app.config["SLEEP"]))

    _smtp_close(conn)
    maillogtext_list.append(
        {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sendto": "Mailudsendelse er færdig!",
            "email_adr": "",
        }
    )


def fredagsbar_worker(mailtext, smstext, all_fredagsbar_member, db, app, friday_date):
    print("Starter mail udsendelse\n")
    # sms auth
    auth_headers = {"Accept": "application/json"}
    auth_payload = "grant_type=password&username=Allerup&password=" + app.config["SURESMS_API_PW"]

    r = requests.post(
        "https://api.suresms.com/json/token", data=auth_payload, headers=auth_headers
    )
    auth_response = json.loads(r.text)
    time.sleep(1)
    # ---------
    del maillogtext_list[:]
    me = app.config["ME"]
    time_str = time.strftime("%Y-%m-%d %H:%M:%S")
    conn = None

    with app.app_context():
        for member in all_fredagsbar_member:
            if member.person_email is not None and member.person_email != "":
                html = (
                    """<html>
<body>
<h2><font face="verdana" size="5">Fredagsbar på fredag i Allerup Forsamlingshus</font></h2>
<font face="verdana">
<p>"""
                    + mailtext.replace("##dato##", friday_date.strftime("%d-%m-%Y"), 1)
                    .replace("##navn##", member.person_fistName)
                    .replace("\n", "<br/>")
                    + """</p>
</font>
<img src="https://resurser.dannisgaard.dk/images/fredagsbar-skilt.jpg" width="780" height="709" border="0" alt="Fredagsbar i Allerup Forsamlingshus"/>
</body>
</html>
"""
                )
                msg = _build_message(
                    me,
                    member.person_email,
                    "Fredagsbar i Allerup Forsamlingshus",
                    html,
                )

                # python -m smtpd -c DebuggingServer -n localhost:1025 for test
                if app.config["SMTPHOST"]:
                    conn = _smtp_send(app, conn, me, member.person_email, msg)

                maillogtext_list.append(
                    {
                        "time": time_str,
                        "sendto": member.person_fistName,
                        "email_adr": member.person_email,
                    }
                )
                message = (
                    "Sendt mail til: "
                    + member.person_fistName
                    + " ("
                    + member.person_email
                    + ")"
                )
                newlog = Log(time=time_str, message=message)
                db.session.add(newlog)
                db.session.commit()

            if member.person_phone is not None:
                # send sms
                payload = {
                    "MessageID": "etId",
                    "MessageText": smstext.replace(
                        "##dato##", friday_date.strftime("%d-%m-%Y"), 1
                    ).replace("##navn##", member.person_fistName),
                    "ToPhoneNumbers": member.person_phone,
                    "SenderID": "Allerup Bar",
                    "SendAsFlash": False,
                    "HasCallBackURL": "",
                    "RequiredDeliveryUTCDateTime": friday_date.isoformat(),
                    "ScheduleDaily": False,
                    "ScheduleDailyExceptWeekend": False,
                    "ScheduleWeekly": False,
                    "ScheduleMonthly": False,
                    "ScheduleYearly": False,
                }

                if "access_token" in auth_response.keys():
                    headers = {
                        "Authorization": "Bearer " + str(auth_response["access_token"])
                    }

                    r = requests.post(
                        "https://api.suresms.com/json/api/Message",
                        data=payload,
                        headers=headers,
                    )
                    message = (
                        "Sendt sms til: "
                        + member.person_fistName
                        + " ("
                        + member.person_phone
                        + ")"
                    )
                    newsmslog = Log(time=time_str, message=message)
                    db.session.add(newsmslog)
                    db.session.commit()

            time.sleep(float(app.config["SLEEP"]))

    _smtp_close(conn)
    maillogtext_list.append(
        {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sendto": "Mailudsendelse er færdig!",
            "email_adr": "",
        }
    )


@mail_blueprint.route("/sendmaillogtext")
def sendmaillogtext():
    d = send_mail()
    return jsonify(d)


def send_mail():
    return maillogtext_list
