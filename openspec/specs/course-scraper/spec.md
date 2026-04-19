# Course Scraper CLI Specification

## Purpose

Provide a CLI tool that scrapes pesticide management training course data from the APHIA website, persists it to SQLite, and sends Telegram notifications for new courses.

## Capabilities

### course-scraping

The system SHALL scrape training course listings from the APHIA website API endpoint with fixed query parameters (district=中部, city=雲林縣, status=已核准).

The system SHALL automatically paginate through all results using `pagesize=100` and incrementing the `page` parameter.

The system SHALL parse the HTML table response, extracting the following fields from each `<tr class="select-this">` row:
- Course number (CA_NO) from the anchor href
- Class date
- Course name
- Credit hours
- District
- Organizer
- Status
- Max enrollment
- Current enrollment
- Eligibility requirements

The system SHALL fetch the detail page for each course that does NOT already exist in the database.

The system SHALL parse the detail page HTML table, extracting:
- Organizer, class date range, class hours, location
- Contact name, phone, email
- Registration deadline, max enrollment, eligibility
- Course content, approval status, credit hours
- Whether it is government-organized in-service training

### data-persistence

The system SHALL use SQLite as the data store, with the database file located at `data/courses.db` relative to the working directory.

The system SHALL automatically create the database schema on first use.

The system SHALL use `course_no` (CA_NO) as the primary key for both courses and course_details tables.

The system SHALL perform upsert operations (INSERT OR REPLACE) when saving course data.

The system SHALL maintain a `notified` boolean field on each course record to track Telegram notification status.

### telegram-notification

The system SHALL read `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` from environment variables or a `.env` file.

The system SHALL query all courses where `notified = false` and send a formatted message for each to the Telegram Bot.

The system SHALL format messages with course name, date, location, organizer, credit hours, contact information, and a link to the detail page.

The system SHALL mark each course as `notified = true` in the database only AFTER successful message delivery.

The system SHALL NOT send duplicate notifications for the same course.

### course-listing

The system SHALL provide a CLI command to display all courses stored in the database.

The system SHALL display courses in a formatted table or list output in the terminal.

## Scenarios

### Scenario: First-time scrape
- Given an empty database
- When the user runs `agri-course scrape`
- Then the system creates the database, scrapes all course listings, fetches details for each course, and stores them in the database

### Scenario: Incremental scrape
- Given a database with existing courses
- When the user runs `agri-course scrape`
- Then the system scrapes all course listings, identifies new courses not in the database, fetches details only for new courses, and upserts all course list data

### Scenario: Send notifications
- Given a database with 3 un-notified courses
- When the user runs `agri-course notify`
- Then the system sends 3 Telegram messages and marks all 3 courses as notified

### Scenario: No duplicate notifications
- Given all courses in the database are already notified
- When the user runs `agri-course notify`
- Then the system sends zero messages

### Scenario: Scrape and notify in one step
- When the user runs `agri-course run`
- Then the system performs scrape followed by notify sequentially

### Scenario: List courses
- Given a database with courses
- When the user runs `agri-course list`
- Then the system displays all courses in a formatted output
