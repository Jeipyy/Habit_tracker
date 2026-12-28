-- Versión 1. El corredor de migración controla versión y transacción.
CREATE TABLE members (
    id serial PRIMARY KEY,
    username text UNIQUE NOT NULL CHECK (btrim(username) <> ''),
    email text UNIQUE NOT NULL,
    password_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    theme text NOT NULL DEFAULT 'system' CHECK (theme IN ('system','light','dark'))
);
CREATE TABLE routines (
    id serial PRIMARY KEY,
    user_id integer NOT NULL REFERENCES members ON DELETE CASCADE,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100 AND btrim(name) <> ''),
    description text,
    created_at timestamptz NOT NULL DEFAULT now(),
    known_from date NOT NULL DEFAULT current_date,
    legacy_streak integer,
    UNIQUE(user_id, name)
);
CREATE TABLE completions (
    habit_id integer REFERENCES routines ON DELETE CASCADE,
    day date NOT NULL,
    recorded_at timestamptz DEFAULT now(), -- NULL si solo conocemos la fecha antigua
    PRIMARY KEY (habit_id, day)
);
CREATE TABLE pauses (
    habit_id integer REFERENCES routines ON DELETE CASCADE,
    first_day date NOT NULL,
    resumed date CHECK (resumed >= first_day),
    PRIMARY KEY (habit_id, first_day)
);
CREATE UNIQUE INDEX one_open_pause ON pauses(habit_id) WHERE resumed IS NULL;
CREATE TABLE migration_version (
    version integer PRIMARY KEY,
    diagnostic text[] NOT NULL
);
