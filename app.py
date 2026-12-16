from functools import wraps
import re

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import get_db_connection, test_db_connection
from translations import translate

app = Flask(__name__)
app.config.from_object(Config)
csrf = CSRFProtect(app)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_REGEX = re.compile(r"^[0-9]{10,15}$")


def get_all_sports():
    """Fetch all sports categories from MySQL ordered by name."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, name, description FROM sports ORDER BY id ASC")
            return cursor.fetchall()
    finally:
        conn.close()


def login_required(role=None):
    """Protect routes based on authenticated user session and role."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            user_id = session.get("user_id")
            user_role = session.get("user_role")
            if not user_id or not user_role:
                flash(t("msg_login_required"), "warning")
                if role == "coach":
                    return redirect(url_for("coach_login"))
                return redirect(url_for("player_login"))

            if role and user_role != role:
                flash(t("msg_access_denied"), "danger")
                if user_role == "coach":
                    return redirect(url_for("coach_dashboard"))
                return redirect(url_for("player_dashboard"))

            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


def current_language():
    lang = session.get("lang", Config.DEFAULT_LANGUAGE)
    if lang not in Config.SUPPORTED_LANGUAGES:
        lang = Config.DEFAULT_LANGUAGE
    return lang


def t(key, **kwargs):
    return translate(key, lang=current_language(), **kwargs)


@app.context_processor
def inject_globals():
    """Inject language state, translation helper, and configuration into all templates."""
    return {
        "current_lang": current_language(),
        "t": t,
        "sports_categories": Config.SPORTS_CATEGORIES,
        "view_endpoints": set(app.view_functions.keys()),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/db-check")
def db_check():
    try:
        ok = test_db_connection()
        return jsonify({"status": "connected" if ok else "error", "database": Config.MYSQL_DB}), 200
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/set-language/<lang>")
def set_language(lang):
    if lang in Config.SUPPORTED_LANGUAGES:
        session["lang"] = lang
        session.permanent = True
        flash(t("msg_lang_changed"), "success")
    next_url = request.referrer or url_for("index")
    return redirect(next_url)


@app.route("/player/register", methods=["GET", "POST"])
def player_register():
    if session.get("user_role") == "player":
        return redirect(url_for("player_dashboard"))

    sports_list = get_all_sports()
    selected_sport = request.args.get("sport", "").strip()
    form_data = {}

    if request.method == "POST":
        form_data = {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "mobile_number": request.form.get("mobile_number", "").strip(),
            "age": request.form.get("age", "").strip(),
            "gender": request.form.get("gender", "").strip(),
            "village": request.form.get("village", "").strip(),
            "district": request.form.get("district", "").strip(),
            "sport_id": request.form.get("sport_id", "").strip(),
        }
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if len(form_data["full_name"]) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not EMAIL_REGEX.match(form_data["email"]):
            errors.append("Please enter a valid email address.")
        if not MOBILE_REGEX.match(form_data["mobile_number"]):
            errors.append("Mobile number must contain 10 to 15 digits.")
        try:
            age_val = int(form_data["age"])
            if age_val < 8 or age_val > 60:
                errors.append("Age must be between 8 and 60.")
        except ValueError:
            age_val = None
            errors.append("Please enter a valid numeric age.")

        if form_data["gender"] not in ("Male", "Female", "Other"):
            errors.append("Please select a valid gender.")
        if not form_data["village"] or not form_data["district"]:
            errors.append("Village and district are required.")
        try:
            sport_id_val = int(form_data["sport_id"])
        except ValueError:
            sport_id_val = None
            errors.append("Please select a valid sports category.")

        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        if not errors:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT id FROM players WHERE email = %s", (form_data["email"],))
                    if cursor.fetchone():
                        errors.append("An account with this email already exists.")
                    else:
                        cursor.execute("SELECT id FROM sports WHERE id = %s", (sport_id_val,))
                        if not cursor.fetchone():
                            errors.append("Selected sport does not exist.")
                        else:
                            pw_hash = generate_password_hash(password)
                            cursor.execute(
                                """
                                INSERT INTO players
                                (full_name, email, mobile_number, password_hash, age, gender, village, district, sport_id)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                                """,
                                (
                                    form_data["full_name"],
                                    form_data["email"],
                                    form_data["mobile_number"],
                                    pw_hash,
                                    age_val,
                                    form_data["gender"],
                                    form_data["village"],
                                    form_data["district"],
                                    sport_id_val,
                                ),
                            )
                            conn.commit()
                            flash(t("msg_reg_success"), "success")
                            return redirect(url_for("player_login"))
            finally:
                conn.close()

        for err in errors:
            flash(err, "danger")

    return render_template(
        "player_register.html",
        sports_list=sports_list,
        selected_sport=selected_sport,
        form_data=form_data,
    )


@app.route("/player/login", methods=["GET", "POST"])
def player_login():
    if session.get("user_role") == "player":
        return redirect(url_for("player_dashboard"))

    email_value = ""
    if request.method == "POST":
        email_value = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email_value or not password:
            flash("Email and password are required.", "danger")
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT id, full_name, email, password_hash FROM players WHERE email = %s",
                        (email_value,),
                    )
                    player = cursor.fetchone()
            finally:
                conn.close()

            if player and check_password_hash(player["password_hash"], password):
                session.pop("user_id", None)
                session.pop("user_role", None)
                session["user_id"] = player["id"]
                session["user_role"] = "player"
                session["user_name"] = player["full_name"]
                session["user_email"] = player["email"]
                flash(t("msg_login_welcome", name=player["full_name"]), "success")
                return redirect(url_for("player_dashboard"))
            flash(t("msg_invalid_creds"), "danger")

    return render_template("player_login.html", email_value=email_value)


@app.route("/player/dashboard")
@login_required(role="player")
def player_dashboard():
    player_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.*, s.name AS sport_name
                FROM players p
                LEFT JOIN sports s ON p.sport_id = s.id
                WHERE p.id = %s
                """,
                (player_id,),
            )
            player = cursor.fetchone()
            if not player:
                session.clear()
                flash("Player account not found.", "warning")
                return redirect(url_for("player_login"))

            cursor.execute(
                """
                SELECT pf.*, s.name AS sport_name
                FROM performance pf
                LEFT JOIN sports s ON pf.sport_id = s.id
                WHERE pf.player_id = %s
                ORDER BY pf.created_at DESC
                """,
                (player_id,),
            )
            performances = cursor.fetchall()

            cursor.execute(
                """
                SELECT *
                FROM achievements
                WHERE player_id = %s
                ORDER BY award_year DESC, created_at DESC
                """,
                (player_id,),
            )
            achievements = cursor.fetchall()

            cursor.execute(
                "SELECT COUNT(*) AS total FROM shortlisted_players WHERE player_id = %s",
                (player_id,),
            )
            shortlist_count = cursor.fetchone()["total"]
    finally:
        conn.close()

    return render_template(
        "player_dashboard.html",
        player=player,
        performances=performances,
        achievements=achievements,
        shortlist_count=shortlist_count,
        open_section=request.args.get("open", ""),
    )


@app.route("/player/performance/add", methods=["GET", "POST"])
@login_required(role="player")
def add_performance():
    if request.method == "GET":
        return redirect(url_for("player_dashboard", open="performance"))

    player_id = session["user_id"]
    metric_title = request.form.get("metric_title", "").strip()
    metric_value = request.form.get("metric_value", "").strip()
    matches_raw = request.form.get("matches_played", "0").strip() or "0"
    fitness_score = request.form.get("fitness_score", "").strip() or None
    event_date = request.form.get("event_date", "").strip() or None
    notes = request.form.get("notes", "").strip() or None

    errors = []
    if not metric_title or not metric_value:
        errors.append("Metric title and score/value are required.")
    try:
        matches_played = int(matches_raw)
        if matches_played < 0 or matches_played > 10000:
            errors.append("Matches played must be between 0 and 10000.")
    except ValueError:
        matches_played = 0
        errors.append("Matches played must be a valid number.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("player_dashboard", open="performance"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT sport_id FROM players WHERE id = %s", (player_id,))
            player_row = cursor.fetchone()
            sport_id = player_row["sport_id"] if player_row else None

            cursor.execute(
                """
                INSERT INTO performance
                (player_id, sport_id, metric_title, metric_value, matches_played, fitness_score, event_date, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (player_id, sport_id, metric_title, metric_value, matches_played, fitness_score, event_date, notes),
            )
            conn.commit()
            flash(t("msg_perf_added"), "success")
    finally:
        conn.close()

    return redirect(url_for("player_dashboard"))


@app.route("/player/performance/delete/<int:perf_id>", methods=["POST"])
@login_required(role="player")
def delete_performance(perf_id):
    player_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM performance WHERE id = %s AND player_id = %s",
                (perf_id, player_id),
            )
            conn.commit()
            if cursor.rowcount > 0:
                flash(t("msg_perf_deleted"), "success")
            else:
                flash("Performance record not found.", "warning")
    finally:
        conn.close()
    return redirect(url_for("player_dashboard"))


@app.route("/player/achievement/add", methods=["GET", "POST"])
@login_required(role="player")
def add_achievement():
    if request.method == "GET":
        return redirect(url_for("player_dashboard", open="achievement"))

    player_id = session["user_id"]
    title = request.form.get("title", "").strip()
    level = request.form.get("level", "").strip()
    award_year_raw = request.form.get("award_year", "").strip()
    description = request.form.get("description", "").strip() or None

    errors = []
    if not title:
        errors.append("Achievement title is required.")
    if level not in ("Village", "Taluk", "District", "State", "National"):
        errors.append("Please select a valid achievement level.")
    try:
        award_year = int(award_year_raw)
        if award_year < 1990 or award_year > 2030:
            errors.append("Year must be between 1990 and 2030.")
    except ValueError:
        award_year = 2026
        errors.append("Please enter a valid numeric year.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("player_dashboard", open="achievement"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO achievements (player_id, title, level, award_year, description)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (player_id, title, level, award_year, description),
            )
            conn.commit()
            flash(t("msg_ach_added"), "success")
    finally:
        conn.close()

    return redirect(url_for("player_dashboard"))


@app.route("/player/achievement/delete/<int:ach_id>", methods=["POST"])
@login_required(role="player")
def delete_achievement(ach_id):
    player_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM achievements WHERE id = %s AND player_id = %s",
                (ach_id, player_id),
            )
            conn.commit()
            if cursor.rowcount > 0:
                flash(t("msg_ach_deleted"), "success")
            else:
                flash("Achievement not found.", "warning")
    finally:
        conn.close()
    return redirect(url_for("player_dashboard"))


@app.route("/player/profile", methods=["GET", "POST"])
@login_required(role="player")
def player_profile():
    player_id = session["user_id"]
    sports_list = get_all_sports()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        mobile_number = request.form.get("mobile_number", "").strip()
        age_raw = request.form.get("age", "").strip()
        gender = request.form.get("gender", "").strip()
        village = request.form.get("village", "").strip()
        district = request.form.get("district", "").strip()
        sport_id_raw = request.form.get("sport_id", "").strip()
        bio = request.form.get("bio", "").strip()

        errors = []
        if len(full_name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not MOBILE_REGEX.match(mobile_number):
            errors.append("Mobile number must contain 10 to 15 digits.")
        try:
            age_val = int(age_raw)
            if age_val < 8 or age_val > 60:
                errors.append("Age must be between 8 and 60.")
        except ValueError:
            age_val = None
            errors.append("Please enter a valid numeric age.")

        if gender not in ("Male", "Female", "Other"):
            errors.append("Please select a valid gender.")
        if not village or not district:
            errors.append("Village and district are required.")
        try:
            sport_id_val = int(sport_id_raw)
        except ValueError:
            sport_id_val = None
            errors.append("Please select a valid sports category.")

        if not errors:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE players
                        SET full_name = %s,
                            mobile_number = %s,
                            age = %s,
                            gender = %s,
                            village = %s,
                            district = %s,
                            sport_id = %s,
                            bio = %s
                        WHERE id = %s
                        """,
                        (full_name, mobile_number, age_val, gender, village, district, sport_id_val, bio, player_id),
                    )
                    conn.commit()
                    session["user_name"] = full_name
                    flash(t("msg_profile_updated"), "success")
                    return redirect(url_for("player_dashboard"))
            finally:
                conn.close()

        for err in errors:
            flash(err, "danger")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM players WHERE id = %s", (player_id,))
            player = cursor.fetchone()
    finally:
        conn.close()

    if not player:
        flash("Player profile not found.", "warning")
        return redirect(url_for("player_login"))

    return render_template("player_profile.html", player=player, sports_list=sports_list)


@app.route("/coach/register", methods=["GET", "POST"])
def coach_register():
    if session.get("user_role") == "coach":
        return redirect(url_for("coach_dashboard"))

    sports_list = get_all_sports()
    form_data = {}

    if request.method == "POST":
        form_data = {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "mobile_number": request.form.get("mobile_number", "").strip(),
            "organization": request.form.get("organization", "").strip(),
            "district": request.form.get("district", "").strip(),
            "sport_id": request.form.get("sport_id", "").strip(),
            "experience_years": request.form.get("experience_years", "0").strip(),
        }
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if len(form_data["full_name"]) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not EMAIL_REGEX.match(form_data["email"]):
            errors.append("Please enter a valid email address.")
        if not MOBILE_REGEX.match(form_data["mobile_number"]):
            errors.append("Mobile number must contain 10 to 15 digits.")
        if not form_data["organization"] or not form_data["district"]:
            errors.append("Organization and district are required.")
        try:
            sport_id_val = int(form_data["sport_id"])
        except ValueError:
            sport_id_val = None
            errors.append("Please select a scouting sport.")
        try:
            exp_val = int(form_data["experience_years"])
            if exp_val < 0 or exp_val > 60:
                errors.append("Experience years must be between 0 and 60.")
        except ValueError:
            exp_val = 0
            errors.append("Please enter valid numeric years of experience.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        if not errors:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT id FROM coaches WHERE email = %s", (form_data["email"],))
                    if cursor.fetchone():
                        errors.append("A coach account with this email already exists.")
                    else:
                        cursor.execute("SELECT id FROM sports WHERE id = %s", (sport_id_val,))
                        if not cursor.fetchone():
                            errors.append("Selected sport does not exist.")
                        else:
                            pw_hash = generate_password_hash(password)
                            cursor.execute(
                                """
                                INSERT INTO coaches
                                (full_name, email, mobile_number, password_hash, organization, district, sport_id, experience_years)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                """,
                                (
                                    form_data["full_name"],
                                    form_data["email"],
                                    form_data["mobile_number"],
                                    pw_hash,
                                    form_data["organization"],
                                    form_data["district"],
                                    sport_id_val,
                                    exp_val,
                                ),
                            )
                            conn.commit()
                            flash(t("msg_coach_reg_success"), "success")
                            return redirect(url_for("coach_login"))
            finally:
                conn.close()

        for err in errors:
            flash(err, "danger")

    return render_template("coach_register.html", sports_list=sports_list, form_data=form_data)


@app.route("/coach/login", methods=["GET", "POST"])
def coach_login():
    if session.get("user_role") == "coach":
        return redirect(url_for("coach_dashboard"))

    email_value = ""
    if request.method == "POST":
        email_value = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email_value or not password:
            flash("Email and password are required.", "danger")
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT id, full_name, email, password_hash FROM coaches WHERE email = %s",
                        (email_value,),
                    )
                    coach = cursor.fetchone()
            finally:
                conn.close()

            if coach and check_password_hash(coach["password_hash"], password):
                session.pop("user_id", None)
                session.pop("user_role", None)
                session["user_id"] = coach["id"]
                session["user_role"] = "coach"
                session["user_name"] = coach["full_name"]
                session["user_email"] = coach["email"]
                flash(t("msg_coach_welcome", name=coach["full_name"]), "success")
                return redirect(url_for("coach_dashboard"))
            flash(t("msg_invalid_creds"), "danger")

    return render_template("coach_login.html", email_value=email_value)


@app.route("/coach/dashboard")
@login_required(role="coach")
def coach_dashboard():
    coach_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.*, s.name AS sport_name
                FROM coaches c
                LEFT JOIN sports s ON c.sport_id = s.id
                WHERE c.id = %s
                """,
                (coach_id,),
            )
            coach = cursor.fetchone()
            if not coach:
                session.clear()
                flash("Coach account not found.", "warning")
                return redirect(url_for("coach_login"))

            cursor.execute("SELECT COUNT(*) AS total FROM players")
            total_players = cursor.fetchone()["total"]

            cursor.execute(
                "SELECT COUNT(*) AS total FROM players WHERE sport_id = %s",
                (coach["sport_id"],),
            )
            sport_players_count = cursor.fetchone()["total"]

            cursor.execute(
                "SELECT COUNT(*) AS total FROM shortlisted_players WHERE coach_id = %s",
                (coach_id,),
            )
            shortlist_count = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT p.id, p.full_name, p.village, p.district, p.age, s.name AS sport_name
                FROM players p
                LEFT JOIN sports s ON p.sport_id = s.id
                ORDER BY p.created_at DESC
                LIMIT 6
                """
            )
            recent_players = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "coach_dashboard.html",
        coach=coach,
        total_players=total_players,
        sport_players_count=sport_players_count,
        shortlist_count=shortlist_count,
        recent_players=recent_players,
    )


@app.route("/coach/search")
@login_required(role="coach")
def search_players():
    coach_id = session["user_id"]
    search_query = request.args.get("q", "").strip()
    selected_sport_id = request.args.get("sport_id", "").strip()
    selected_district = request.args.get("district", "").strip()

    sports_list = get_all_sports()
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT DISTINCT district FROM players WHERE district <> '' ORDER BY district ASC")
            districts_list = [row["district"] for row in cursor.fetchall()]

            query = """
                SELECT p.*, s.name AS sport_name
                FROM players p
                LEFT JOIN sports s ON p.sport_id = s.id
                WHERE 1=1
            """
            params = []

            if search_query:
                like_term = f"%{search_query}%"
                query += " AND (p.full_name LIKE %s OR p.village LIKE %s OR p.district LIKE %s OR COALESCE(p.bio, '') LIKE %s OR COALESCE(s.name, '') LIKE %s)"
                params.extend([like_term, like_term, like_term, like_term, like_term])

            if selected_sport_id:
                try:
                    query += " AND p.sport_id = %s"
                    params.append(int(selected_sport_id))
                except ValueError:
                    pass

            if selected_district:
                query += " AND LOWER(p.district) = LOWER(%s)"
                params.append(selected_district)

            query += " ORDER BY p.created_at DESC"
            cursor.execute(query, tuple(params))
            players = cursor.fetchall()

            player_ids = [p["id"] for p in players]
            perf_by_player = {pid: [] for pid in player_ids}
            ach_by_player = {pid: [] for pid in player_ids}

            if player_ids:
                placeholders = ", ".join(["%s"] * len(player_ids))
                cursor.execute(
                    f"SELECT * FROM performance WHERE player_id IN ({placeholders}) ORDER BY created_at DESC",
                    tuple(player_ids),
                )
                for row in cursor.fetchall():
                    perf_by_player[row["player_id"]].append(row)

                cursor.execute(
                    f"SELECT * FROM achievements WHERE player_id IN ({placeholders}) ORDER BY award_year DESC, created_at DESC",
                    tuple(player_ids),
                )
                for row in cursor.fetchall():
                    ach_by_player[row["player_id"]].append(row)

            for player in players:
                player["performances"] = perf_by_player.get(player["id"], [])
                player["achievements"] = ach_by_player.get(player["id"], [])

            cursor.execute(
                "SELECT player_id FROM shortlisted_players WHERE coach_id = %s",
                (coach_id,),
            )
            shortlisted_ids = {row["player_id"] for row in cursor.fetchall()}
    finally:
        conn.close()

    return render_template(
        "search_players.html",
        players=players,
        sports_list=sports_list,
        districts_list=districts_list,
        search_query=search_query,
        selected_sport_id=selected_sport_id,
        selected_district=selected_district,
        shortlisted_ids=shortlisted_ids,
    )


@app.route("/coach/shortlist/add/<int:player_id>", methods=["POST"])
@login_required(role="coach")
def add_to_shortlist(player_id):
    coach_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, full_name FROM players WHERE id = %s", (player_id,))
            player = cursor.fetchone()
            if not player:
                flash("Player not found.", "warning")
                return redirect(url_for("search_players"))

            cursor.execute(
                """
                INSERT IGNORE INTO shortlisted_players (coach_id, player_id, status)
                VALUES (%s, %s, 'Shortlisted')
                """,
                (coach_id, player_id),
            )
            conn.commit()
            if cursor.rowcount > 0:
                flash(t("msg_shortlist_added", name=player["full_name"]), "success")
            else:
                flash(t("msg_shortlist_exists", name=player["full_name"]), "info")
    finally:
        conn.close()

    return redirect(request.referrer or url_for("search_players"))


@app.route("/coach/shortlist")
@login_required(role="coach")
def shortlist():
    coach_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT sp.id AS shortlist_id, sp.status, sp.scout_notes, sp.created_at AS shortlisted_at,
                       p.id AS player_id, p.full_name, p.email, p.mobile_number, p.age, p.gender,
                       p.village, p.district, s.name AS sport_name
                FROM shortlisted_players sp
                INNER JOIN players p ON sp.player_id = p.id
                LEFT JOIN sports s ON p.sport_id = s.id
                WHERE sp.coach_id = %s
                ORDER BY sp.updated_at DESC, sp.created_at DESC
                """,
                (coach_id,),
            )
            shortlisted = cursor.fetchall()
    finally:
        conn.close()

    return render_template("shortlist.html", shortlisted=shortlisted)


@app.route("/coach/shortlist/update/<int:shortlist_id>", methods=["POST"])
@login_required(role="coach")
def update_shortlist(shortlist_id):
    coach_id = session["user_id"]
    status = request.form.get("status", "Shortlisted").strip()
    scout_notes = request.form.get("scout_notes", "").strip() or None

    if status not in ("Shortlisted", "Under Review", "Trial Invited", "Selected"):
        flash("Invalid shortlist status.", "danger")
        return redirect(url_for("shortlist"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE shortlisted_players
                SET status = %s, scout_notes = %s
                WHERE id = %s AND coach_id = %s
                """,
                (status, scout_notes, shortlist_id, coach_id),
            )
            conn.commit()
            if cursor.rowcount > 0:
                flash(t("msg_shortlist_updated"), "success")
            else:
                flash("Shortlist entry not found.", "warning")
    finally:
        conn.close()

    return redirect(url_for("shortlist"))


@app.route("/coach/shortlist/remove/<int:shortlist_id>", methods=["POST"])
@login_required(role="coach")
def remove_shortlist(shortlist_id):
    coach_id = session["user_id"]
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM shortlisted_players WHERE id = %s AND coach_id = %s",
                (shortlist_id, coach_id),
            )
            conn.commit()
            if cursor.rowcount > 0:
                flash(t("msg_shortlist_removed"), "success")
            else:
                flash("Shortlist entry not found.", "warning")
    finally:
        conn.close()

    return redirect(url_for("shortlist"))


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("user_role", None)
    session.pop("user_name", None)
    session.pop("user_email", None)
    flash(t("msg_logged_out"), "success")
    return redirect(url_for("index"))


@app.errorhandler(404)
def page_not_found(error):
    flash("The requested page was not found.", "warning")
    return redirect(url_for("index"))


@app.errorhandler(500)
def internal_server_error(error):
    orig = getattr(error, "original_exception", error)
    app.logger.exception("Unhandled server error: %s", orig)
    if app.debug and orig is not error:
        raise orig
    return (
        render_template("error.html", error_message=f"{type(orig).__name__}: {orig}"),
        500,
    )


if __name__ == "__main__":
    import os

    debug_mode = os.getenv("FLASK_DEBUG", "1") == "1" or os.getenv("FLASK_ENV", "development") == "development"
    app.run(debug=debug_mode)
