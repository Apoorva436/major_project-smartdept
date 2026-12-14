// src/data/activityManagementData.js - Static UI Taxonomies Only
// All activity, event, participant, timeline, budget, and feedback records live in PostgreSQL.

export const ACTIVITY_TYPES = [
  'Cultural Activities',
  'Workshop',
  'Seminar',
  'Guest Lecture',
  'FDP',
  'Hackathon',
  'Technical Competition',
  'Industrial Visit',
  'Club Activity',
  'Department Meeting',
  'Parent Meeting',
  'Placement Activity',
  'Training Program',
  'Project Review',
  'Other',
];

export const LIFECYCLE_STAGES = [
  { id: 'draft', label: 'Draft', step: 1 },
  { id: 'submitted', label: 'Submitted', step: 2 },
  { id: 'under_review', label: 'Under Review', step: 3 },
  { id: 'approved', label: 'Approved', step: 4 },
  { id: 'scheduled', label: 'Scheduled', step: 5 },
  { id: 'ongoing', label: 'Ongoing', step: 6 },
  { id: 'completed', label: 'Completed', step: 7 },
  { id: 'report_generated', label: 'Report Generated', step: 8 },
];
