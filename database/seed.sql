-- =====================================================================
-- Seed Data for Automated Attendance System for Rural Schools
-- =====================================================================

-- Users (passwords hashed using SHA-256 for demo: password is 'admin123' and 'teacher123')
-- SHA-256('admin123') = 240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9
-- SHA-256('teacher123') = 8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918
INSERT INTO users (user_id, username, password_hash, role) VALUES
('USR-001', 'admin', '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9', 'Admin'),
('USR-002', 'ananya.teacher', '8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918', 'Teacher'),
('USR-003', 'rajesh.teacher', '8c6976e5b5410415bde908bd4dee15dfb167a9c873fc4bb8a81f6f2ab448a918', 'Teacher');

-- Classes
INSERT INTO classes (class_id, class_name, section, academic_year) VALUES
('CLS-8A', 'Class 8', 'A', '2026-2027'),
('CLS-8B', 'Class 8', 'B', '2026-2027'),
('CLS-9A', 'Class 9', 'A', '2026-2027'),
('CLS-10A', 'Class 10', 'A', '2026-2027');

-- Teachers
INSERT INTO teachers (teacher_id, name, email, phone, subject, user_id) VALUES
('TCH-101', 'Ananya Sharma', 'ananya.sharma@ruraledu.org', '+91 98765 43210', 'Mathematics', 'USR-002'),
('TCH-102', 'Rajesh Kumar', 'rajesh.kumar@ruraledu.org', '+91 98765 43211', 'Science', 'USR-003');

-- Subjects
INSERT INTO subjects (subject_id, subject_name, teacher_id) VALUES
('SUB-001', 'Mathematics', 'TCH-101'),
('SUB-002', 'Science', 'TCH-102'),
('SUB-003', 'Social Studies', 'TCH-101'),
('SUB-004', 'English', 'TCH-102');

-- Students for Class 8 - Section A
-- Ravi (ST101) is the featured high-risk student from page 7 of the specification
INSERT INTO students (student_id, name, roll_number, class_id, section, parent_phone, photo, qr_code_data) VALUES
('ST101', 'Ravi Kumar', '01', 'CLS-8A', 'A', '+91 98111 22334', '/static/photos/ST101.jpg', '{"student_id":"ST101","name":"Ravi Kumar","class_id":"CLS-8A"}'),
('ST102', 'Priya Patel', '02', 'CLS-8A', 'A', '+91 98111 22335', '/static/photos/ST102.jpg', '{"student_id":"ST102","name":"Priya Patel","class_id":"CLS-8A"}'),
('ST103', 'Amit Singh', '03', 'CLS-8A', 'A', '+91 98111 22336', '/static/photos/ST103.jpg', '{"student_id":"ST103","name":"Amit Singh","class_id":"CLS-8A"}'),
('ST104', 'Sunita Verma', '04', 'CLS-8A', 'A', '+91 98111 22337', '/static/photos/ST104.jpg', '{"student_id":"ST104","name":"Sunita Verma","class_id":"CLS-8A"}'),
('ST105', 'Manoj Das', '05', 'CLS-8A', 'A', '+91 98111 22338', '/static/photos/ST105.jpg', '{"student_id":"ST105","name":"Manoj Das","class_id":"CLS-8A"}'),
('ST106', 'Kavita Joshi', '06', 'CLS-8A', 'A', '+91 98111 22339', '/static/photos/ST106.jpg', '{"student_id":"Kavita Joshi","student_id":"ST106","class_id":"CLS-8A"}'),
('ST107', 'Deepak Yadav', '07', 'CLS-8A', 'A', '+91 98111 22340', '/static/photos/ST107.jpg', '{"student_id":"ST107","name":"Deepak Yadav","class_id":"CLS-8A"}'),
('ST108', 'Geeta Devi', '08', 'CLS-8A', 'A', '+91 98111 22341', '/static/photos/ST108.jpg', '{"student_id":"ST108","name":"Geeta Devi","class_id":"CLS-8A"}'),
('ST109', 'Suresh Meena', '09', 'CLS-8A', 'A', '+91 98111 22342', '/static/photos/ST109.jpg', '{"student_id":"ST109","name":"Suresh Meena","class_id":"CLS-8A"}'),
('ST110', 'Pooja Rani', '10', 'CLS-8A', 'A', '+91 98111 22343', '/static/photos/ST110.jpg', '{"student_id":"ST110","name":"Pooja Rani","class_id":"CLS-8A"}'),
('ST111', 'Rahul Mondal', '11', 'CLS-8A', 'A', '+91 98111 22344', '/static/photos/ST111.jpg', '{"student_id":"ST111","name":"Rahul Mondal","class_id":"CLS-8A"}'),
('ST112', 'Anjali Kumari', '12', 'CLS-8A', 'A', '+91 98111 22345', '/static/photos/ST112.jpg', '{"student_id":"ST112","name":"Anjali Kumari","class_id":"CLS-8A"}');

-- Today's Attendance Sample (matches 31 August 2026 example from PDF p.5-6)
INSERT INTO attendance (attendance_id, student_id, class_id, date, time, status, attendance_method, sync_status, synced_at) VALUES
('ATT-8A-001', 'ST101', 'CLS-8A', '2026-08-31', '08:58:12', 'Absent', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-002', 'ST102', 'CLS-8A', '2026-08-31', '08:55:04', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-003', 'ST103', 'CLS-8A', '2026-08-31', '08:55:20', 'Present', 'Face Recognition', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-004', 'ST104', 'CLS-8A', '2026-08-31', '08:55:40', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-005', 'ST105', 'CLS-8A', '2026-08-31', '08:56:02', 'Absent', 'Manual', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-006', 'ST106', 'CLS-8A', '2026-08-31', '08:56:15', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-007', 'ST107', 'CLS-8A', '2026-08-31', '08:56:33', 'Present', 'Face Recognition', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-008', 'ST108', 'CLS-8A', '2026-08-31', '08:56:50', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-009', 'ST109', 'CLS-8A', '2026-08-31', '08:57:10', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-010', 'ST110', 'CLS-8A', '2026-08-31', '08:57:30', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-011', 'ST111', 'CLS-8A', '2026-08-31', '08:57:45', 'Present', 'QR Code', 'Synced', '2026-08-31 11:30:00'),
('ATT-8A-012', 'ST112', 'CLS-8A', '2026-08-31', '08:58:00', 'Present', 'Face Recognition', 'Synced', '2026-08-31 11:30:00');

-- Notifications Log sample from p. 6
INSERT INTO parent_notifications (notification_id, student_id, parent_phone, channel, message, sent_at, status) VALUES
('NOTIF-001', 'ST101', '+91 98111 22334', 'SMS', 'Dear Parent, Your child Ravi was marked absent from Class 8-A on 31 August 2026. - School Attendance System', '2026-08-31 11:35:10', 'Queued');
