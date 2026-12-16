CREATE DATABASE IF NOT EXISTS rural_sports_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE rural_sports_db;

CREATE TABLE IF NOT EXISTS sports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

INSERT IGNORE INTO sports (name, description) VALUES
('Cricket', 'Batting, bowling, all-rounder match records and district league stats.'),
('Football', 'Goals, assists, stamina, and rural club tournament performance.'),
('Volleyball', 'Spikes, blocks, serves, and inter-village championship highlights.'),
('Kabaddi', 'Raid points, tackle streaks, agility, and rural mat & mud records.'),
('Athletics', 'Sprints, long distance, jumps, throws, and verified timing records.'),
('Badminton', 'Singles & doubles rankings, match wins, and agility scores.');

CREATE TABLE IF NOT EXISTS players (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    mobile_number VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    age INT NOT NULL,
    gender VARCHAR(20) NOT NULL,
    village VARCHAR(120) NOT NULL,
    district VARCHAR(120) NOT NULL,
    sport_id INT NULL,
    bio TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_players_sport
        FOREIGN KEY (sport_id) REFERENCES sports(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS coaches (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    mobile_number VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    organization VARCHAR(150) NOT NULL,
    district VARCHAR(120) NOT NULL,
    sport_id INT NULL,
    experience_years INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_coaches_sport
        FOREIGN KEY (sport_id) REFERENCES sports(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS performance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT NOT NULL,
    sport_id INT NULL,
    metric_title VARCHAR(120) NOT NULL,
    metric_value VARCHAR(80) NOT NULL,
    matches_played INT NOT NULL DEFAULT 0,
    fitness_score VARCHAR(50) NULL,
    event_date DATE NULL,
    notes TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_performance_player
        FOREIGN KEY (player_id) REFERENCES players(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_performance_sport
        FOREIGN KEY (sport_id) REFERENCES sports(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS achievements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    level VARCHAR(50) NOT NULL,
    award_year INT NOT NULL,
    description TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_achievements_player
        FOREIGN KEY (player_id) REFERENCES players(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shortlisted_players (
    id INT AUTO_INCREMENT PRIMARY KEY,
    coach_id INT NOT NULL,
    player_id INT NOT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'Shortlisted',
    scout_notes TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_coach_player (coach_id, player_id),
    CONSTRAINT fk_shortlist_coach
        FOREIGN KEY (coach_id) REFERENCES coaches(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_shortlist_player
        FOREIGN KEY (player_id) REFERENCES players(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;
