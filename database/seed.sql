-- Sample content for the fictional Northbridge University.
-- Idempotent: rows are only inserted when they do not already exist.
-- Admin users are NOT seeded here (passwords must be hashed): use `flask create-admin`.

INSERT INTO departments (name, description, head) VALUES
 ('Computer Science', 'Algorithms, software engineering, artificial intelligence, cybersecurity and cloud computing, taught in labs that mirror industry practice.', 'Prof. Elena Marchetti'),
 ('Electrical Engineering', 'Power systems, embedded electronics, telecommunications and control engineering with strong links to regional industry.', 'Prof. Daniel Okafor'),
 ('Business & Economics', 'Finance, management, entrepreneurship and applied economics, with a focus on sustainable and data-driven decision making.', 'Prof. Amira Haddad'),
 ('Life Sciences', 'Biology, biochemistry and biotechnology, combining modern laboratory training with field research.', 'Prof. Thomas Lindqvist'),
 ('Humanities & Languages', 'Literature, linguistics, history and modern languages that build critical thinking and intercultural skills.', 'Prof. Sofia Ramos'),
 ('Mathematics & Physics', 'Pure and applied mathematics, statistics and physics, from theory to computational modelling.', 'Prof. Hiroshi Tanaka')
ON CONFLICT (name) DO NOTHING;

INSERT INTO announcements (title, content, category, is_pinned, department_id, published_at)
SELECT v.title, v.content, v.category, v.is_pinned,
       (SELECT id FROM departments WHERE name = v.dept), now() - v.age
FROM (VALUES
 ('Spring semester registration is now open',
  'Online registration for the spring semester is open until 20 January. Students must meet their academic advisor before confirming their course selection. Late registration is possible for one week with an administrative fee.',
  'Academic', TRUE, NULL::varchar, interval '1 day'),
 ('Cloud Computing lab: new GPU cluster available',
  'The Computer Science department has opened a new GPU cluster for coursework and research projects. Access requests are submitted through the department office. An introductory workshop takes place next Tuesday at 14:00 in Lab B2.',
  'Research', FALSE, 'Computer Science', interval '3 days'),
 ('Mid-term examination timetable published',
  'The mid-term examination timetable is available at the registrar office and on each department notice board. Students must bring a valid student card. Any conflict between two exams must be reported before the end of the week.',
  'Exams', FALSE, NULL::varchar, interval '5 days'),
 ('Annual Career Fair - 12 March',
  'More than 60 companies will attend the Annual Career Fair in the Great Hall. Bring printed copies of your CV and register for the interview slots through the Business & Economics department page.',
  'Events', TRUE, 'Business & Economics', interval '7 days'),
 ('Library opening hours during the exam period',
  'During the exam period the central library is open from 07:30 to midnight, Monday to Sunday. Silent study rooms can be booked up to 48 hours in advance at the front desk.',
  'Student Life', FALSE, NULL::varchar, interval '9 days'),
 ('Call for applications: undergraduate research grants',
  'Life Sciences invites second and third-year students to apply for summer research grants. Applications include a one-page project outline and a recommendation from a faculty member. The deadline is 1 February.',
  'Research', FALSE, 'Life Sciences', interval '12 days'),
 ('Updated tuition payment procedure',
  'From this semester tuition can be paid in two instalments through the finance office. Receipts must be uploaded to the student portal within five working days of payment.',
  'Administration', FALSE, NULL::varchar, interval '15 days')
) AS v(title, content, category, is_pinned, dept, age)
WHERE NOT EXISTS (SELECT 1 FROM announcements a WHERE a.title = v.title);
