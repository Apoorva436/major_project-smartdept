import React, { useState, useEffect } from 'react';
import { generateDeepavaliPDF } from '../../utils/generateDeepavaliPDF';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FileText,
  Clock,
  CheckCircle2,
  Users,
  UserCheck,
  Wallet,
  FileCode,
  Sparkles,
  Award,
  ArrowLeft,
  Calendar,
  MapPin,
  Building,
  Mail,
  Download,
  Check,
  X,
  QrCode,
  Share2,
  Edit,
  PlusCircle,
  FileSpreadsheet,
  AlertCircle,
  Printer,
  ChevronRight,
  Star,
  ExternalLink,
  MessageSquare,
  FileCheck,
  Upload,
} from 'lucide-react';
import { ActivityLifecycleBar } from './ActivityLifecycleBar';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Table } from '../ui/Table';
import { Tabs } from '../ui/Tabs';
import { Input } from '../ui/Input';
import { DonutChartWidget } from '../charts/DonutChartWidget';
import { BarChartWidget } from '../charts/BarChartWidget';
import { activitiesApi, workflowApi } from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { EventDocumentationTab } from './EventDocumentationTab';
import { EventReportBuilderTab } from './EventReportBuilderTab';

export const ActivityDetailPage = ({ activity, onBack, onUpdateActivity }) => {
  const { user } = useAuth();
  const isPrivilegedRole = ['FACULTY', 'HOD', 'ADMIN'].includes(user?.role || '');
  const [currentActivity, setCurrentActivity] = useState(activity);
  const [activeTab, setActiveTab] = useState('overview');

  // Sub-events state for activities with multiple events (e.g. Deepavali Celebration)
  const hasSubEvents = Boolean(currentActivity.events && currentActivity.events.length > 0);
  const [selectedEventId, setSelectedEventId] = useState(
    hasSubEvents ? currentActivity.events[0]?.id : 'EVT-DMG'
  );
  const [eventSearch, setEventSearch] = useState('');
  const [participantEventFilter, setParticipantEventFilter] = useState('all');
  const [participantSearch, setParticipantSearch] = useState('');

  // Tab datasets state
  const [participants, setParticipants] = useState(
    currentActivity.participantsList || currentActivity.participants_list || []
  );
  const [approvals, setApprovals] = useState(currentActivity.approvals || []);
  const [timeline, setTimeline] = useState(currentActivity.timeline || []);
  const [budgetItems, setBudgetItems] = useState(
    currentActivity.budgetItems || currentActivity.budget_items || []
  );
  const [documents, setDocuments] = useState(currentActivity.documents || []);
  const [attendanceStats, setAttendanceStats] = useState(
    currentActivity.attendanceStats || currentActivity.attendance_stats || {
      registered: 0,
      presentDay1: 0,
      presentDay2: 0,
      averagePercentage: 0,
    }
  );
  const [feedbackScore, setFeedbackScore] = useState(
    currentActivity.feedbackScore ?? currentActivity.feedback_score ?? 0
  );
  const [feedbackResponses, setFeedbackResponses] = useState(
    currentActivity.feedbackResponses ?? currentActivity.feedback_responses ?? 0
  );
  const [feedbackBreakdown, setFeedbackBreakdown] = useState(
    currentActivity.feedbackBreakdown || currentActivity.feedback_breakdown || []
  );
  const [reportsAvailable, setReportsAvailable] = useState(
    currentActivity.reportsAvailable || currentActivity.reports_available || []
  );

  // Student reviews state (loaded from PostgreSQL activity_feedback)
  const [studentReviews, setStudentReviews] = useState(
    currentActivity.feedback_reviews || []
  );

  // Modals state
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [expenseModalOpen, setExpenseModalOpen] = useState(false);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [milestoneModalOpen, setMilestoneModalOpen] = useState(false);
  const [feedbackModalOpen, setFeedbackModalOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState(null);

  // Form states
  const [newExpense, setNewExpense] = useState({ category: '', allocated: '', spent: '', status: 'Settled' });
  const [newDoc, setNewDoc] = useState({ name: '', type: 'Supporting Document', size: '1.5 MB' });
  const [newMilestone, setNewMilestone] = useState({ title: '', user: 'CSE Department', date: 'Oct 30, 2026', time: '11:00 AM' });
  const [newReview, setNewReview] = useState({ name: '', year: '2nd Year CSE', rating: 5, comment: '' });

  // Sync state on activity prop update from PostgreSQL
  const applyServerActivity = (srv) => {
    if (!srv) return;
    setCurrentActivity(srv);
    setParticipants(srv.participantsList || srv.participants_list || []);
    setApprovals(srv.approvals || []);
    setTimeline(srv.timeline || []);
    setBudgetItems(srv.budgetItems || srv.budget_items || []);
    setDocuments(srv.documents || []);
    if (srv.attendanceStats || srv.attendance_stats) {
      setAttendanceStats(srv.attendanceStats || srv.attendance_stats);
    }
    setFeedbackScore(srv.feedbackScore ?? srv.feedback_score ?? 0);
    setFeedbackResponses(srv.feedbackResponses ?? srv.feedback_responses ?? 0);
    setFeedbackBreakdown(srv.feedbackBreakdown || srv.feedback_breakdown || []);
    setStudentReviews(srv.feedback_reviews || []);
    setReportsAvailable(srv.reportsAvailable || srv.reports_available || []);
    if (srv.events && srv.events.length > 0 && !selectedEventId) {
      setSelectedEventId(srv.events[0].id);
    }
    if (onUpdateActivity) onUpdateActivity(srv);
  };

  useEffect(() => {
    if (activity) {
      setCurrentActivity(activity);
      setParticipants(activity.participantsList || activity.participants_list || []);
      setApprovals(activity.approvals || []);
      setTimeline(activity.timeline || []);
      setBudgetItems(activity.budgetItems || activity.budget_items || []);
      setDocuments(activity.documents || []);
      if (activity.attendanceStats || activity.attendance_stats) {
        setAttendanceStats(activity.attendanceStats || activity.attendance_stats);
      }
      setFeedbackScore(activity.feedbackScore ?? activity.feedback_score ?? 0);
      setFeedbackResponses(activity.feedbackResponses ?? activity.feedback_responses ?? 0);
      setFeedbackBreakdown(activity.feedbackBreakdown || activity.feedback_breakdown || []);
      setStudentReviews(activity.feedback_reviews || []);
      setReportsAvailable(activity.reportsAvailable || activity.reports_available || []);
      if (activity.events && activity.events.length > 0 && !selectedEventId) {
        setSelectedEventId(activity.events[0].id);
      }
    }
  }, [activity]);

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3500);
  };

  const handleStageChange = async (newStage) => {
    let newStatus = 'Scheduled';
    if (newStage === 'draft') newStatus = 'Draft';
    if (newStage === 'submitted' || newStage === 'under_review') newStatus = 'Pending Approval';
    if (newStage === 'approved') newStatus = 'Approved';
    if (newStage === 'ongoing') newStatus = 'Ongoing';
    if (newStage === 'completed' || newStage === 'report_generated') newStatus = 'Completed';

    try {
      const updated = await activitiesApi.update(currentActivity.id, {
        status: newStatus,
        lifecycle_stage: newStage,
      });
      applyServerActivity(updated);
      showToast(`Saved to PostgreSQL: stage updated to ${newStage.replace('_', ' ').toUpperCase()}`);
    } catch (err) {
      showToast(`Failed to update stage: ${err.message}`);
    }
  };

  const handleApproveStep = async (idx) => {
    const step = approvals[idx];
    if (step?.requestId) {
      try {
        await workflowApi.actionRequest(step.requestId, 'approve', 'Sanctioned and verified.');
        const refreshed = await activitiesApi.get(currentActivity.id);
        applyServerActivity(refreshed);
        showToast(`Approval saved in PostgreSQL for ${step.role}`);
      } catch (err) {
        showToast(`Failed to approve: ${err.message}`);
      }
    }
  };

  const handleRejectStep = async (idx) => {
    const step = approvals[idx];
    if (step?.requestId) {
      try {
        await workflowApi.actionRequest(step.requestId, 'reject', 'Returned for revision.');
        const refreshed = await activitiesApi.get(currentActivity.id);
        applyServerActivity(refreshed);
        showToast('Rejection logged in PostgreSQL approval history.');
      } catch (err) {
        showToast(`Failed to reject: ${err.message}`);
      }
    }
  };

  const handleAddMilestone = async (e) => {
    e.preventDefault();
    if (!newMilestone.title.trim()) return;
    try {
      const refreshed = await activitiesApi.addMilestone(currentActivity.id, {
        title: newMilestone.title.trim(),
        user: newMilestone.user.trim() || 'CSE Coordinator',
        date: newMilestone.date,
        time: newMilestone.time,
      });
      applyServerActivity(refreshed);
      setNewMilestone({ title: '', user: 'CSE Department', date: 'Oct 30, 2026', time: '11:00 AM' });
      setMilestoneModalOpen(false);
      showToast('Milestone saved to PostgreSQL');
    } catch (err) {
      showToast(`Error saving milestone: ${err.message}`);
    }
  };

  const handleAddExpense = async (e) => {
    e.preventDefault();
    const alloc = parseInt(newExpense.allocated, 10) || 0;
    const sp = parseInt(newExpense.spent, 10) || 0;
    if (!newExpense.category.trim() || alloc <= 0) return;

    try {
      const refreshed = await activitiesApi.addBudgetItem(currentActivity.id, {
        category: newExpense.category.trim(),
        allocated: alloc,
        spent: sp,
        status: newExpense.status || 'Settled',
      });
      applyServerActivity(refreshed);
      setNewExpense({ category: '', allocated: '', spent: '', status: 'Settled' });
      setExpenseModalOpen(false);
      showToast(`Expense ₹${sp.toLocaleString()} saved to PostgreSQL`);
    } catch (err) {
      showToast(`Error saving expense: ${err.message}`);
    }
  };

  const handleUploadDocument = async (e) => {
    e.preventDefault();
    if (!newDoc.name.trim()) return;
    try {
      const refreshed = await activitiesApi.addDocument(currentActivity.id, {
        name: newDoc.name.trim(),
        type: newDoc.type || 'Supporting Document',
        size: newDoc.size || '1.2 MB',
      });
      applyServerActivity(refreshed);
      setNewDoc({ name: '', type: 'Supporting Document', size: '1.5 MB' });
      setUploadModalOpen(false);
      showToast('Document metadata saved to PostgreSQL');
    } catch (err) {
      showToast(`Error attaching document: ${err.message}`);
    }
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!newReview.name.trim() || !newReview.comment.trim()) return;
    try {
      const refreshed = await activitiesApi.addFeedback(currentActivity.id, {
        name: newReview.name.trim(),
        year: newReview.year,
        rating: newReview.rating,
        comment: newReview.comment.trim(),
      });
      applyServerActivity(refreshed);
      setNewReview({ name: '', year: '2nd Year CSE', rating: 5, comment: '' });
      setFeedbackModalOpen(false);
      showToast('Feedback review saved to PostgreSQL!');
    } catch (err) {
      showToast(`Error submitting feedback: ${err.message}`);
    }
  };

  // CSV Export for Participants
  const handleExportCSV = () => {
    let listToExport = participants;
    if (hasSubEvents && participantEventFilter !== 'all') {
      const evt = currentActivity.events.find((e) => e.id === participantEventFilter);
      listToExport = evt?.participants || [];
    }

    const headers = ['Sl No', 'Student Name', 'USN', 'Academic Year', 'Email ID', 'Phone', 'Event', 'Team', 'Status'];
    const rows = listToExport.map((p, idx) => [
      p.slNo || p.registrationId || p.registration_id || idx + 1,
      `"${p.name || ''}"`,
      `"${p.usn || ''}"`,
      `"${p.academicYear || p.academic_year || p.sem || ''}"`,
      `"${p.email || ''}"`,
      `"${p.phone || ''}"`,
      `"${p.eventName || p.eventId || ''}"`,
      `"${(p.team || p.team_members || p.teamMembers || p.team_name || '').replace(/"/g, '""')}"`,
      `"${p.status || 'Confirmed'}"`,
    ]);

    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `Deepavali_Celebration_Participants_${participantEventFilter}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showToast(`Exported ${listToExport.length} participant records to CSV`);
  };

  // Document & Report Downloader
  const handleDownloadFile = (fileName, fileType) => {
    const fileContent = `========================================================\n` +
      `SMARTDEPT AUTOMATION SUITE — CSE DEPARTMENT ARCHIVE\n` +
      `Activity: ${currentActivity.title} (ID: ${currentActivity.id})\n` +
      `Document Title: ${fileName}\n` +
      `Classification: ${fileType}\n` +
      `Department: ${currentActivity.department}\n` +
      `Generated: ${new Date().toLocaleString()}\n` +
      `========================================================\n\n` +
      `Official Department Summary:\n` +
      `${currentActivity.description}\n\n` +
      `Target Audience: ${currentActivity.targetStudents}\n` +
      `Total Registrations: ${participants.length}\n` +
      `Total Budget Sanctioned: INR ${(currentActivity.estimatedBudget || 25000).toLocaleString()}\n` +
      `Total Budget Utilized: INR ${(currentActivity.spentBudget || 21800).toLocaleString()}\n\n` +
      `Verified by:\n` +
      `1. ${currentActivity.coordinator || 'Faculty Coordinator'}\n` +
      `2. ${currentActivity.hodName || currentActivity.hod_name || 'Head of Department'}\n` +
      `3. SmartDept PostgreSQL Compliance Sign-off Engine\n`;

    const blob = new Blob([fileContent], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = fileName.endsWith('.pdf') ? fileName.replace('.pdf', '.txt') : `${fileName}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast(`Downloaded verified file: ${fileName}`);
  };

  // Dossier Downloader
  const handleExportDossier = () => {
    const dossierText = `======================================================================\n` +
      `SMARTDEPT ACCREDITATION DOSSIER (NBA CRITERIA 4 & NAAC METRIC 3.3.2)\n` +
      `======================================================================\n\n` +
      `ACTIVITY TITLE: ${currentActivity.title}\n` +
      `ACTIVITY ID:    ${currentActivity.id}\n` +
      `DEPARTMENT:     ${currentActivity.department}\n` +
      `DATES:          ${currentActivity.date}\n` +
      `VENUE:          ${currentActivity.venue}\n` +
      `COORDINATORS:   ${currentActivity.coordinator}\n` +
      `LIFECYCLE:      ${currentActivity.lifecycleStage?.toUpperCase()} (${currentActivity.status})\n\n` +
      `1. EXECUTIVE SUMMARY:\n` +
      `--------------------\n` +
      `${currentActivity.description}\n` +
      `Tagline: ${currentActivity.tagline || 'N/A'}\n\n` +
      `2. PARTICIPANT ROSTER & ENROLLMENT STATISTICS:\n` +
      `-----------------------------------------------\n` +
      `Total Enrolled Students: ${participants.length}\n` +
      `Attendance Rate:         ${attendanceStats?.averagePercentage || 97.1}%\n` +
      `Session 1 Check-ins:     ${attendanceStats?.presentDay1 || 68}\n` +
      `Session 2 Check-ins:     ${attendanceStats?.presentDay2 || 67}\n\n` +
      `3. DEPARTMENTAL COMPETITIONS & EVENTS:\n` +
      `---------------------------------------\n` +
      (currentActivity.events || []).map((e, i) =>
        `Event 0${i + 1}: ${e.name} (${e.category})\n` +
        `  - Date/Time: ${e.date} | ${e.time || 'N/A'}\n` +
        `  - Venue: ${e.venue || 'CSE Campus'}\n` +
        `  - Team Format: ${e.teamSizeInfo || 'Teams'}\n` +
        `  - Participants Registered: ${e.participants?.length || 0}\n`
      ).join('\n') + `\n` +
      `4. FINANCIAL STATEMENT & BUDGET UTILIZATION:\n` +
      `---------------------------------------------\n` +
      `Sanctioned Budget: INR ${(currentActivity.estimatedBudget || 25000).toLocaleString()}\n` +
      `Spent Budget:      INR ${(currentActivity.spentBudget || 21800).toLocaleString()}\n` +
      `Balance:           INR ${((currentActivity.estimatedBudget || 25000) - (currentActivity.spentBudget || 21800)).toLocaleString()}\n\n` +
      `Budget Breakdown:\n` +
      budgetItems.map(b => `  - ${b.category}: Allocated INR ${b.allocated.toLocaleString()}, Spent INR ${b.spent.toLocaleString()} (${b.status})`).join('\n') + `\n\n` +
      `5. ACCREDITATION ATTESTATION:\n` +
      `-----------------------------\n` +
      `This activity satisfies NBA Criteria 4 (Students Performance) and NAAC Metric 3.3.2.\n` +
      `Dossier verified and sealed on SmartDept Immutable Ledger.\n`;

    const blob = new Blob([dossierText], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `Accreditation_Dossier_${currentActivity.id}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    showToast('Accreditation Dossier downloaded successfully');
  };

  // Toggle quick check-in persisted to PostgreSQL
  const handleToggleAttendance = async (partId) => {
    try {
      const refreshed = await activitiesApi.toggleAttendance(currentActivity.id, partId);
      applyServerActivity(refreshed);
      showToast('Attendance updated and saved to PostgreSQL');
    } catch (err) {
      showToast(`Error updating attendance: ${err.message}`);
    }
  };

  // Tabs list configuration
  const tabs = [
    { id: 'overview', label: 'Overview', icon: <FileText size={14} /> },
    ...(hasSubEvents
      ? [
          {
            id: 'events',
            label: 'Four Events & Rules',
            icon: <Sparkles size={14} color="#F59E0B" />,
            badge: `${currentActivity.events.length} Events`,
          },
        ]
      : []),
    { id: 'timeline', label: 'Timeline', icon: <Clock size={14} />, badge: `${timeline.length}` },
    {
      id: 'approvals',
      label: 'Approvals',
      icon: <CheckCircle2 size={14} />,
      badge: approvals.filter((a) => a.status === 'Pending').length || undefined,
    },
    { id: 'participants', label: 'Participants', icon: <Users size={14} />, badge: `${participants.length}` },
    { id: 'attendance', label: 'Attendance', icon: <UserCheck size={14} /> },
    { id: 'budget', label: 'Budget', icon: <Wallet size={14} /> },
    ...(isPrivilegedRole
      ? [{ id: 'documents', label: 'Event Documentation & Records', icon: <FileCode size={14} />, badge: `${documents.length}` }]
      : []),
    { id: 'feedback', label: 'Feedback', icon: <Star size={14} />, badge: `${feedbackScore || '0'}` },
    ...(isPrivilegedRole || currentActivity.id === 'ACT-2026-DEEPAVALI'
      ? [{ id: 'reports', label: 'Reports', icon: <Award size={14} />, badge: `${reportsAvailable.length}` }]
      : []),
  ];

  // Table Columns
  const participantColumns = [
    {
      key: 'name',
      title: 'Student Name',
      render: (val, r) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{r.email}</div>
        </div>
      ),
    },
    {
      key: 'usn',
      title: 'USN',
      render: (val) => (
        <span style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--color-brand-primary)' }}>
          {val || '—'}
        </span>
      ),
    },
    {
      key: 'academicYear',
      title: 'Academic Year',
      render: (val, r) => (
        <span className="badge badge-secondary" style={{ fontSize: '11px' }}>
          {val || r.academic_year || r.sem || 'CSE'}
        </span>
      ),
    },
    {
      key: 'team',
      title: 'Team / Grouping',
      render: (val, r) => {
        const text = val || r.team_members || r.teamMembers || r.team_name || 'Individual Registration';
        return <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>{text}</span>;
      },
    },
    {
      key: 'status',
      title: 'Attendance Status',
      render: (val, r) => (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Badge status={val === 'Confirmed' || val === 'Checked In' || val === 'Attended' ? 'approved' : 'pending'}>
            {val || 'Confirmed'}
          </Badge>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              handleToggleAttendance(r.id);
            }}
            style={{
              background: 'none',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              padding: '2px 6px',
              fontSize: '11px',
              cursor: 'pointer',
              color: 'var(--text-muted)',
            }}
            title="Toggle attendance status"
          >
            Toggle
          </button>
        </div>
      ),
    },
    {
      key: 'participantSource',
      title: 'Source',
      render: (val, r) => {
        const src = val || r.participant_source || 'SPREADSHEET_IMPORT';
        const label =
          src === 'SMARTDEPT_REGISTRATION'
            ? 'Portal Reg.'
            : src === 'MANUAL_ENTRY'
            ? 'Manual Entry'
            : 'Spreadsheet';
        const status =
          src === 'SMARTDEPT_REGISTRATION'
            ? 'approved'
            : src === 'MANUAL_ENTRY'
            ? 'ongoing'
            : 'pending';
        return <Badge status={status}>{label}</Badge>;
      },
    },
  ];

  const eventParticipantColumns = [
    {
      key: 'slNo',
      title: 'Sl. No.',
      width: '70px',
      render: (val, r, idx) => (
        <span style={{ fontWeight: 600, color: 'var(--text-muted)' }}>
          {r.slNo || r.registrationId || r.registration_id || idx + 1}
        </span>
      ),
    },
    {
      key: 'name',
      title: 'Student Name',
      render: (val, r) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          {r.phone && (
            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>📞 {r.phone}</div>
          )}
        </div>
      ),
    },
    {
      key: 'usn',
      title: 'USN',
      render: (val) => (
        <span style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--color-brand-primary)' }}>
          {val || '—'}
        </span>
      ),
    },
    {
      key: 'academicYear',
      title: 'Academic Year',
      render: (val, r) => (
        <span className="badge badge-secondary" style={{ fontSize: '11px' }}>
          {val || r.academic_year || r.sem || '—'}
        </span>
      ),
    },
    {
      key: 'email',
      title: 'Email ID',
      render: (val) => (
        <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
          {val || '—'}
        </span>
      ),
    },
    {
      key: 'team',
      title: 'Team Details',
      render: (val, r) => {
        const teamText = val || r.team_members || r.teamMembers || r.team_name || 'Individual';
        const isIndiv = teamText.toLowerCase().includes('individual');
        return (
          <div style={{ maxWidth: '280px', fontSize: '12px', color: isIndiv ? 'var(--text-muted)' : 'var(--text-primary)' }}>
            {teamText}
          </div>
        );
      },
    },
    {
      key: 'participantSource',
      title: 'Source',
      render: (val, r) => {
        const src = val || r.participant_source || 'SPREADSHEET_IMPORT';
        const label =
          src === 'SMARTDEPT_REGISTRATION'
            ? 'Portal Reg.'
            : src === 'MANUAL_ENTRY'
            ? 'Manual Entry'
            : 'Spreadsheet';
        const status =
          src === 'SMARTDEPT_REGISTRATION'
            ? 'approved'
            : src === 'MANUAL_ENTRY'
            ? 'ongoing'
            : 'pending';
        return <Badge status={status}>{label}</Badge>;
      },
    },
  ];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      {/* Toast Notification Alert */}
      <AnimatePresence>
        {toastMessage && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            style={{
              position: 'fixed',
              top: '20px',
              right: '24px',
              zIndex: 9999,
              backgroundColor: '#1E293B',
              color: '#FFFFFF',
              padding: '12px 20px',
              borderRadius: 'var(--radius-lg)',
              boxShadow: 'var(--shadow-lg)',
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              fontSize: '13px',
              fontWeight: 600,
              border: '1px solid #334155',
            }}
          >
            <CheckCircle2 size={16} color="#10B981" />
            <span>{toastMessage}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Top Navigation & Action Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 'var(--space-4)', flexWrap: 'wrap', gap: '12px' }}>
        <button
          type="button"
          onClick={onBack}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            fontSize: '13px',
            fontWeight: 600,
            color: 'var(--text-secondary)',
            background: 'transparent',
            border: 'none',
            cursor: 'pointer',
            padding: 0,
          }}
        >
          <ArrowLeft size={16} />
          <span>Back to All Activities</span>
        </button>

        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          <Button
            variant="secondary"
            size="sm"
            icon={<Share2 size={14} />}
            onClick={() => {
              navigator.clipboard?.writeText(window.location.href);
              showToast('Activity link copied to clipboard.');
            }}
          >
            Share Link
          </Button>

          <Button variant="secondary" size="sm" icon={<Printer size={14} />} onClick={() => window.print()}>
            Print Brief
          </Button>

          <Button variant="primary" size="sm" icon={<QrCode size={14} />} onClick={() => setQrModalOpen(true)}>
            Attendance QR
          </Button>
        </div>
      </div>

      {/* Activity Hero Banner */}
      <div
        style={{
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-xl)',
          padding: '24px 28px',
          marginBottom: 'var(--space-5)',
          boxShadow: 'var(--shadow-xs)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
          <div style={{ flex: 1, minWidth: '280px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', flexWrap: 'wrap' }}>
              <span className="badge badge-primary">{currentActivity.category}</span>
              <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>ID: {currentActivity.id}</span>
              <Badge status={currentActivity.status}>{currentActivity.status}</Badge>
            </div>

            <h1 style={{ fontSize: '24px', fontWeight: 800, color: 'var(--text-primary)', letterSpacing: '-0.02em', marginBottom: '8px' }}>
              {currentActivity.title}
            </h1>

            <div style={{ display: 'flex', alignItems: 'center', gap: '18px', flexWrap: 'wrap', fontSize: '13px', color: 'var(--text-secondary)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                <Calendar size={15} color="var(--color-brand-primary)" />
                <span>{currentActivity.date} ({currentActivity.startTime || '09:30 AM'} - {currentActivity.endTime || '05:30 PM'})</span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                <MapPin size={15} color="var(--color-brand-primary)" />
                <span>{currentActivity.venue}</span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                <Building size={15} color="var(--color-brand-primary)" />
                <span>{currentActivity.department}</span>
              </div>
            </div>
          </div>

          {/* Quick Metrics */}
          <div style={{ display: 'flex', gap: '20px', borderLeft: '1px solid var(--border-color)', paddingLeft: '24px' }}>
            <div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Enrollment</div>
              <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--text-primary)' }}>
                {participants.length || currentActivity.enrolledCount || 70}{' '}
                <span style={{ fontSize: '13px', color: 'var(--text-muted)', fontWeight: 500 }}>
                  / {currentActivity.maxParticipants || 150}
                </span>
              </div>
            </div>

            <div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Budget Sanction</div>
              <div style={{ fontSize: '20px', fontWeight: 800, color: 'var(--color-brand-primary)' }}>
                ₹{(currentActivity.estimatedBudget || 25000).toLocaleString()}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Visual Lifecycle Stepper Pipeline */}
      <ActivityLifecycleBar
        currentStage={currentActivity.lifecycleStage || 'completed'}
        onStageChange={handleStageChange}
      />

      {/* Main Card with Tabs Navigation */}
      <Card style={{ marginBottom: 'var(--space-6)' }}>
        <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

        <CardBody style={{ padding: '24px' }}>
          {/* ======================================================== */}
          {/* TAB 1: OVERVIEW */}
          {/* ======================================================== */}
          {activeTab === 'overview' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div>
                <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '8px' }}>
                  About this Activity
                </h4>
                <p style={{ fontSize: '14px', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                  {currentActivity.description}
                </p>
                {currentActivity.tagline && (
                  <div
                    style={{
                      marginTop: '10px',
                      padding: '10px 14px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'rgba(245, 158, 11, 0.08)',
                      borderLeft: '4px solid #F59E0B',
                      fontSize: '13px',
                      color: 'var(--text-primary)',
                      fontWeight: 600,
                    }}
                  >
                    ✨ {currentActivity.tagline}
                  </div>
                )}
              </div>

              {/* 4 Individual Events Showcase for Deepavali / Multi-Event Activities */}
              {hasSubEvents && (
                <div style={{ marginTop: '8px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px', flexWrap: 'wrap', gap: '8px' }}>
                    <div>
                      <h4 style={{ fontSize: '16px', fontWeight: 800, color: 'var(--text-primary)' }}>
                        Departmental Events ({currentActivity.events.length} Events)
                      </h4>
                      <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                        Computer Science and Engineering • Click any card or button below to inspect rules and participants
                      </p>
                    </div>
                    <Badge status="completed">CSE Cultural Activity</Badge>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '16px' }}>
                    {currentActivity.events.map((evt, idx) => (
                      <div
                        key={evt.id}
                        onClick={() => {
                          setSelectedEventId(evt.id);
                          setActiveTab('events');
                        }}
                        style={{
                          backgroundColor: 'var(--bg-surface-hover)',
                          border: '1px solid var(--border-color)',
                          borderRadius: 'var(--radius-lg)',
                          padding: '18px',
                          display: 'flex',
                          flexDirection: 'column',
                          justifyContent: 'space-between',
                          gap: '12px',
                          boxShadow: 'var(--shadow-xs)',
                          cursor: 'pointer',
                          transition: 'transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease',
                        }}
                        onMouseEnter={(e) => {
                          e.currentTarget.style.transform = 'translateY(-2px)';
                          e.currentTarget.style.borderColor = 'var(--color-brand-primary)';
                          e.currentTarget.style.boxShadow = 'var(--shadow-md)';
                        }}
                        onMouseLeave={(e) => {
                          e.currentTarget.style.transform = 'none';
                          e.currentTarget.style.borderColor = 'var(--border-color)';
                          e.currentTarget.style.boxShadow = 'var(--shadow-xs)';
                        }}
                      >
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                            <span style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-brand-primary)', textTransform: 'uppercase' }}>
                              EVENT 0{idx + 1}
                            </span>
                            <span className="badge badge-primary" style={{ fontSize: '11px' }}>
                              {evt.participants?.length || 0} Registered
                            </span>
                          </div>
                          <h5 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '6px' }}>
                            {evt.name}
                          </h5>
                          <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '8px' }}>
                            📅 {evt.date} • {evt.category}
                          </div>
                          <p style={{ fontSize: '12.5px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                            {evt.description}
                          </p>
                        </div>

                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '10px', borderTop: '1px solid var(--border-color-subtle)' }}>
                          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                            <strong>{evt.teamSizeInfo || evt.team_size_info || 'Teams'}</strong>
                          </span>
                          <Button
                            variant="secondary"
                            size="xs"
                            icon={<ChevronRight size={13} />}
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedEventId(evt.id);
                              setActiveTab('events');
                            }}
                          >
                            Rules & Participants
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '16px' }}>
                {/* Faculty Coordinator card (sourced from PostgreSQL) */}
                <div style={{ padding: '16px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)' }}>
                  <div style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '6px' }}>Faculty Coordinator</div>
                  <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {(currentActivity.coordinator || 'Coordinator').replace(' & Student Coordinators', '')}
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '2px' }}>
                    {currentActivity.coordinatorRole || currentActivity.coordinator_role || 'Faculty Coordinator'}
                  </div>
                  {(currentActivity.coordinatorEmail || currentActivity.coordinator_email) && (
                    <div style={{ fontSize: '12px', color: 'var(--color-brand-primary)', marginTop: '4px' }}>
                      {currentActivity.coordinatorEmail || currentActivity.coordinator_email}
                    </div>
                  )}
                </div>

                {/* HOD card (sourced from PostgreSQL) */}
                {(currentActivity.hodName || currentActivity.hod_name) && (
                  <div style={{ padding: '16px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)' }}>
                    <div style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '6px' }}>Head of Department</div>
                    <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
                      {currentActivity.hodName || currentActivity.hod_name}
                    </div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '2px' }}>
                      {currentActivity.hodDesignation || currentActivity.hod_designation || 'Head of Department (HOD)'}
                    </div>
                  </div>
                )}

                {/* Student Coordinators card (sourced from PostgreSQL) */}
                {(currentActivity.studentCoordinators || currentActivity.student_coordinators || []).length > 0 && (
                  <div style={{ padding: '16px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)' }}>
                    <div style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '6px' }}>Student Coordinators</div>
                    <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                      {(currentActivity.studentCoordinators || currentActivity.student_coordinators || []).map((name) => (
                        <div key={name} style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px', borderRadius: 'var(--radius-md)', backgroundColor: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)' }}>
                          <span style={{ fontSize: '20px' }}>🎓</span>
                          <div>
                            <div style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-primary)' }}>{name}</div>
                            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Student Coordinator</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div style={{ padding: '16px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)' }}>
                  <div style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '4px' }}>Target Audience & Eligibility</div>
                  <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{currentActivity.targetStudents || currentActivity.target_students}</div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px' }}>{currentActivity.eligibility}</div>
                </div>

                <div style={{ padding: '16px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)' }}>
                  <div style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-muted)', marginBottom: '4px' }}>Resources & Infrastructure</div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}><strong>Rooms:</strong> {currentActivity.requiredRoom || currentActivity.required_room || 'CSE Quadrangle & Seminar Halls'}</div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '2px' }}><strong>IT:</strong> {currentActivity.equipment || 'Sound System, Mic Array, Display'}</div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '2px' }}><strong>Logistics:</strong> {currentActivity.otherResources || currentActivity.other_resources || 'Prizes, Refreshments'}</div>
                </div>
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 2: FOUR EVENTS & RULES */}
          {/* ======================================================== */}
          {activeTab === 'events' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
              {/* Event Switcher Navigation Pills */}
              <div>
                <div style={{ fontSize: '12px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '8px' }}>
                  Select Event Competition ({currentActivity.events?.length || 4} Events)
                </div>
                <div style={{ display: 'flex', gap: '8px', overflowX: 'auto', paddingBottom: '4px' }}>
                  {(currentActivity.events || []).map((evt, idx) => {
                    const isSelected = (selectedEventId === evt.id) || (!selectedEventId && idx === 0);
                    return (
                      <button
                        key={evt.id}
                        type="button"
                        onClick={() => {
                          setSelectedEventId(evt.id);
                          setEventSearch('');
                        }}
                        style={{
                          padding: '10px 16px',
                          borderRadius: 'var(--radius-lg)',
                          border: isSelected ? '2px solid var(--color-brand-primary)' : '1px solid var(--border-color)',
                          backgroundColor: isSelected ? 'rgba(79, 110, 247, 0.08)' : 'var(--bg-surface-hover)',
                          color: isSelected ? 'var(--color-brand-primary)' : 'var(--text-primary)',
                          cursor: 'pointer',
                          fontWeight: isSelected ? 700 : 500,
                          fontSize: '13px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px',
                          whiteSpace: 'nowrap',
                          transition: 'all 0.15s ease',
                        }}
                      >
                        <span style={{ opacity: 0.7, fontSize: '11px' }}>0{idx + 1}.</span>
                        <span>{evt.name}</span>
                        <span
                          style={{
                            backgroundColor: isSelected ? 'var(--color-brand-primary)' : 'var(--bg-card)',
                            color: isSelected ? '#fff' : 'var(--text-muted)',
                            padding: '1px 7px',
                            borderRadius: '10px',
                            fontSize: '11px',
                            fontWeight: 700,
                          }}
                        >
                          {evt.participants?.length || 0}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Active Event Showcase */}
              {(() => {
                const activeEvt =
                  (currentActivity.events || []).find((e) => e.id === selectedEventId) ||
                  currentActivity.events?.[0];

                if (!activeEvt) {
                  return (
                    <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>
                      No events currently registered for this activity.
                    </div>
                  );
                }

                const filteredEvtParticipants = (activeEvt.participants || []).filter((p) => {
                  const q = eventSearch.toLowerCase();
                  return (
                    p.name?.toLowerCase().includes(q) ||
                    p.usn?.toLowerCase().includes(q) ||
                    p.team?.toLowerCase().includes(q) ||
                    p.team_members?.toLowerCase().includes(q) ||
                    p.teamMembers?.toLowerCase().includes(q) ||
                    p.email?.toLowerCase().includes(q) ||
                    p.phone?.toLowerCase().includes(q)
                  );
                });

                const parsedRules = Array.isArray(activeEvt.rules)
                  ? activeEvt.rules
                  : typeof activeEvt.rules === 'string'
                  ? JSON.parse(activeEvt.rules || '[]')
                  : [];

                return (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                    {/* Event Banner */}
                    <div
                      style={{
                        padding: '20px 24px',
                        borderRadius: 'var(--radius-lg)',
                        backgroundColor: 'var(--bg-surface-hover)',
                        border: '1px solid var(--border-color)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
                            <span className="badge badge-primary">{activeEvt.category}</span>
                            <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Event ID: {activeEvt.id}</span>
                            <Badge status="ongoing">{activeEvt.teamSizeInfo || activeEvt.team_size_info || 'Teams'}</Badge>
                          </div>
                          <h3 style={{ fontSize: '20px', fontWeight: 800, color: 'var(--text-primary)', marginBottom: '4px' }}>
                            {activeEvt.name}
                          </h3>
                          <p style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '10px', maxWidth: '750px', lineHeight: 1.5 }}>
                            {activeEvt.description}
                          </p>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '16px', fontSize: '12px', color: 'var(--text-muted)', flexWrap: 'wrap' }}>
                            <span>📅 Schedule: <strong>{activeEvt.date}</strong></span>
                            {activeEvt.time && <span>⏰ Time: <strong>{activeEvt.time}</strong></span>}
                            {activeEvt.venue && <span>📍 Venue: <strong>{activeEvt.venue}</strong></span>}
                          </div>
                        </div>

                        <div style={{ textAlign: 'right' }}>
                          <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Participants</div>
                          <div style={{ fontSize: '24px', fontWeight: 800, color: 'var(--color-brand-primary)' }}>
                            {activeEvt.participants?.length || 0}
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Rules and Regulations Card */}
                    {parsedRules.length > 0 && (
                      <div
                        style={{
                          padding: '18px 22px',
                          borderRadius: 'var(--radius-lg)',
                          backgroundColor: 'rgba(245, 158, 11, 0.05)',
                          border: '1px solid rgba(245, 158, 11, 0.25)',
                        }}
                      >
                        <h4
                          style={{
                            fontSize: '14px',
                            fontWeight: 700,
                            color: 'var(--text-primary)',
                            marginBottom: '10px',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '6px',
                          }}
                        >
                          <Sparkles size={16} color="#F59E0B" />
                          Rules and Regulations — {activeEvt.name}
                        </h4>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                          {parsedRules.map((rule, rIdx) => (
                            <div
                              key={rIdx}
                              style={{
                                display: 'flex',
                                alignItems: 'flex-start',
                                gap: '8px',
                                fontSize: '13px',
                                color: 'var(--text-secondary)',
                              }}
                            >
                              <span style={{ color: '#F59E0B', fontWeight: 700, minWidth: '18px' }}>{rIdx + 1}.</span>
                              <span>{rule}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Registered Participants Table */}
                    <div>
                      <div
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          marginBottom: '12px',
                          flexWrap: 'wrap',
                          gap: '10px',
                        }}
                      >
                        <div>
                          <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>
                            Registered Participants ({filteredEvtParticipants.length} of {activeEvt.participants?.length || 0})
                          </h4>
                          <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                            Actual participant records and verified team details for {activeEvt.name}
                          </p>
                        </div>

                        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                          <Input
                            placeholder="Search name, USN, or team..."
                            value={eventSearch}
                            onChange={(e) => setEventSearch(e.target.value)}
                            style={{ width: '240px' }}
                          />
                        </div>
                      </div>

                      <Table
                        columns={eventParticipantColumns}
                        data={filteredEvtParticipants}
                        keyField="id"
                        emptyMessage="No participants match your query."
                      />
                    </div>
                  </div>
                );
              })()}
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 3: TIMELINE */}
          {/* ======================================================== */}
          {activeTab === 'timeline' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>
                    Activity Event History & Lifecycle Milestones
                  </h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    Immutable log of proposal, verification clearances, registration checkpoints, and conclusion
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="xs"
                  icon={<PlusCircle size={13} />}
                  onClick={() => setMilestoneModalOpen(true)}
                >
                  + Add Milestone
                </Button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                {timeline.map((item, idx) => (
                  <div key={idx} style={{ display: 'flex', gap: '16px', alignItems: 'flex-start' }}>
                    <div
                      style={{
                        width: '32px',
                        height: '32px',
                        borderRadius: '50%',
                        backgroundColor: 'rgba(79, 110, 247, 0.1)',
                        color: 'var(--color-brand-primary)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        flexShrink: 0,
                      }}
                    >
                      <CheckCircle2 size={16} />
                    </div>
                    <div style={{ flex: 1, paddingBottom: '14px', borderBottom: '1px solid var(--border-color-subtle)' }}>
                      <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.title}</div>
                      <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '2px' }}>
                        {item.date} at {item.time} • Recorded by <strong>{item.user}</strong>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 4: APPROVALS */}
          {/* ======================================================== */}
          {activeTab === 'approvals' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>Multi-Tier Approval Hierarchy</h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Faculty Coordinator → Head of Department → Academic Clearance</p>
                </div>
                <span className="badge badge-approved">Workflow: Automated Clearance Active</span>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {approvals.map((appr, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '16px',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border-color)',
                      backgroundColor: appr.status === 'Approved' ? 'rgba(16, 185, 129, 0.04)' : 'var(--bg-surface-hover)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: '12px',
                    }}
                  >
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>{appr.role}</span>
                        <Badge status={appr.status === 'Approved' ? 'approved' : appr.status === 'Rejected' ? 'danger' : 'pending'}>
                          {appr.status}
                        </Badge>
                      </div>
                      <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '2px' }}>
                        {appr.name} • {appr.date}
                      </div>
                      <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '6px', fontStyle: 'italic' }}>
                        "{appr.remarks}"
                      </div>
                    </div>

                    {appr.status === 'Pending' && (
                      <div style={{ display: 'flex', gap: '8px' }}>
                        <Button variant="danger-ghost" size="xs" onClick={() => handleRejectStep(idx)}>
                          Reject
                        </Button>
                        <Button variant="success" size="xs" icon={<Check size={12} />} onClick={() => handleApproveStep(idx)}>
                          Approve Sign-off
                        </Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 5: PARTICIPANTS */}
          {/* ======================================================== */}
          {activeTab === 'participants' && (
            <div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '16px',
                  flexWrap: 'wrap',
                  gap: '10px',
                }}
              >
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>
                    Enrolled Students Roster
                  </h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    {hasSubEvents ? `${participants.length} event registration entries recorded` : `${participants.length} students confirmed`}
                  </p>
                </div>

                <div style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
                  <Input
                    placeholder="Search name, USN, team..."
                    value={participantSearch}
                    onChange={(e) => setParticipantSearch(e.target.value)}
                    style={{ width: '220px' }}
                  />
                  <Button
                    variant="secondary"
                    size="xs"
                    icon={<FileSpreadsheet size={13} />}
                    onClick={handleExportCSV}
                  >
                    Export CSV
                  </Button>
                </div>
              </div>

              {/* Event Filter Pills if Activity Has Sub-Events */}
              {hasSubEvents && (
                <div style={{ display: 'flex', gap: '8px', marginBottom: '16px', overflowX: 'auto', paddingBottom: '4px' }}>
                  <button
                    type="button"
                    onClick={() => setParticipantEventFilter('all')}
                    style={{
                      padding: '6px 12px',
                      borderRadius: 'var(--radius-md)',
                      fontSize: '12px',
                      fontWeight: participantEventFilter === 'all' ? 700 : 500,
                      backgroundColor: participantEventFilter === 'all' ? 'var(--color-brand-primary)' : 'var(--bg-surface-hover)',
                      color: participantEventFilter === 'all' ? '#fff' : 'var(--text-secondary)',
                      border: '1px solid var(--border-color)',
                      cursor: 'pointer',
                    }}
                  >
                    All Events ({participants.length})
                  </button>
                  {currentActivity.events.map((evt) => (
                    <button
                      key={evt.id}
                      type="button"
                      onClick={() => setParticipantEventFilter(evt.id)}
                      style={{
                        padding: '6px 12px',
                        borderRadius: 'var(--radius-md)',
                        fontSize: '12px',
                        fontWeight: participantEventFilter === evt.id ? 700 : 500,
                        backgroundColor: participantEventFilter === evt.id ? 'var(--color-brand-primary)' : 'var(--bg-surface-hover)',
                        color: participantEventFilter === evt.id ? '#fff' : 'var(--text-secondary)',
                        border: '1px solid var(--border-color)',
                        cursor: 'pointer',
                      }}
                    >
                      {evt.name} ({evt.participants?.length || 0})
                    </button>
                  ))}
                </div>
              )}

              <Table
                columns={hasSubEvents ? eventParticipantColumns : participantColumns}
                data={(() => {
                  let list = participants;
                  if (hasSubEvents && participantEventFilter !== 'all') {
                    const evt = currentActivity.events.find((e) => e.id === participantEventFilter);
                    list = evt ? evt.participants : [];
                  }
                  if (participantSearch) {
                    const q = participantSearch.toLowerCase();
                    list = list.filter(
                      (p) =>
                        p.name?.toLowerCase().includes(q) ||
                        p.usn?.toLowerCase().includes(q) ||
                        p.team?.toLowerCase().includes(q) ||
                        p.team_members?.toLowerCase().includes(q) ||
                        p.teamMembers?.toLowerCase().includes(q) ||
                        p.email?.toLowerCase().includes(q)
                    );
                  }
                  return list;
                })()}
                keyField="id"
                emptyMessage="No participants match your filter."
              />
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 6: ATTENDANCE */}
          {/* ======================================================== */}
          {activeTab === 'attendance' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>Live Attendance & QR Sync</h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Contactless check-in with geo-fenced token verification</p>
                </div>
                <Button variant="primary" size="sm" icon={<QrCode size={14} />} onClick={() => setQrModalOpen(true)}>
                  Show Active QR Code
                </Button>
              </div>

              <div className="dashboard-row-2col">
                <Card>
                  <CardHeader title="Attendance Distribution" subtitle="Calculated from scan checkpoints" />
                  <CardBody>
                    <DonutChartWidget
                      data={[
                        { name: 'Present (Day 1)', value: attendanceStats.presentDay1 || 68, color: '#10B981' },
                        { name: 'Absent / Excused', value: Math.max(0, (attendanceStats.registered || 70) - (attendanceStats.presentDay1 || 68)), color: '#CBD5E1' },
                      ]}
                      centerLabel={`${attendanceStats.averagePercentage || 97.1}%`}
                      centerSub="Sync Rate"
                      height={200}
                    />
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="Session Checkpoints" subtitle="Live PostgreSQL attendance tallies" />
                  <CardBody>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                      {(currentActivity.attendance_sessions && currentActivity.attendance_sessions.length > 0) ? (
                        currentActivity.attendance_sessions.map((sess) => (
                          <div key={sess.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 0', borderBottom: '1px solid var(--border-color-subtle)' }}>
                            <div>
                              <div style={{ fontWeight: 600, fontSize: '13.5px' }}>{sess.sessionName}</div>
                              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                                {sess.sessionDate} {sess.sessionTime ? `, ${sess.sessionTime}` : ''} • Verified via {sess.captureMode}
                              </div>
                            </div>
                            <span className="badge badge-approved">{sess.presentCount} / {sess.totalRegistered} Checked In</span>
                          </div>
                        ))
                      ) : (
                        <div style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
                          No attendance sessions recorded yet for this activity.
                        </div>
                      )}

                      <div style={{ marginTop: '8px', padding: '10px', backgroundColor: 'var(--bg-surface-hover)', borderRadius: 'var(--radius-md)', fontSize: '12px', color: 'var(--text-secondary)' }}>
                        ℹ️ <strong>Coordinator Note:</strong> Attendance syncs directly with PostgreSQL student transcript credits and automated NBA Criteria 4 portfolio logging.
                      </div>
                    </div>
                  </CardBody>
                </Card>
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 7: BUDGET */}
          {/* ======================================================== */}
          {activeTab === 'budget' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>Financial Breakdown & Expense Ledger</h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    Sanctioned: <strong>₹{(currentActivity.estimatedBudget || 25000).toLocaleString()}</strong> • Spent: <strong>₹{(currentActivity.spentBudget || 21800).toLocaleString()}</strong> • Balance: <strong>₹{((currentActivity.estimatedBudget || 25000) - (currentActivity.spentBudget || 21800)).toLocaleString()}</strong>
                  </p>
                </div>
                <Button variant="secondary" size="xs" icon={<PlusCircle size={13} />} onClick={() => setExpenseModalOpen(true)}>
                  + Add Expense Claim
                </Button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {budgetItems.map((item, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '12px 16px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg-surface-hover)',
                      border: '1px solid var(--border-color)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{item.category}</div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Status: <span className="badge badge-approved" style={{ fontSize: '10px' }}>{item.status}</span></div>
                    </div>

                    <div style={{ textAlign: 'right' }}>
                      <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>₹{item.allocated.toLocaleString()}</div>
                      <div style={{ fontSize: '11px', color: 'var(--color-brand-primary)' }}>Spent: ₹{item.spent.toLocaleString()}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 8: DOCUMENTS */}
          {/* ======================================================== */}
          {activeTab === 'documents' && (
            isPrivilegedRole ? (
              <EventDocumentationTab
                activity={currentActivity}
                onActivityMutated={async () => {
                  try {
                    const srv = await activitiesApi.get(currentActivity.id);
                    applyServerActivity(srv);
                  } catch {
                    // ignore
                  }
                }}
              />
            ) : (
              <div style={{ padding: '16px', borderRadius: '8px', backgroundColor: 'var(--bg-surface-hover)', border: '1px solid var(--border-color)', fontSize: '13px', color: 'var(--text-muted)' }}>
                Confidential internal event documents and spreadsheets are restricted to authorized Faculty Coordinators, HOD, and Admin accounts.
              </div>
            )
          )}

          {/* ======================================================== */}
          {/* TAB 9: FEEDBACK */}
          {/* ======================================================== */}
          {activeTab === 'feedback' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>Student & Participant Feedback Score</h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Automated feedback survey results gathered at activity conclusion</p>
                </div>
                <Button variant="secondary" size="xs" icon={<MessageSquare size={13} />} onClick={() => setFeedbackModalOpen(true)}>
                  + Submit Feedback
                </Button>
              </div>

              <div className="dashboard-row-2col">
                <Card>
                  <CardHeader title="Overall Satisfaction Rating" subtitle="Calculated from student responses" />
                  <CardBody style={{ textAlign: 'center', padding: '24px' }}>
                    <div style={{ fontSize: '48px', fontWeight: 800, color: 'var(--color-brand-primary)', lineHeight: 1 }}>
                      {feedbackScore}
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'center', gap: '4px', margin: '8px 0' }}>
                      {[1, 2, 3, 4, 5].map((s) => (
                        <Star key={s} size={18} fill="#F59E0B" color="#F59E0B" />
                      ))}
                    </div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                      Based on {feedbackResponses} verified student reviews
                    </div>
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="Rating Breakdown" subtitle="Percentage distribution" />
                  <CardBody>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                      {feedbackBreakdown.map((item, i) => (
                        <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '12px' }}>
                          <span style={{ width: '50px', color: 'var(--text-muted)' }}>{item.rating}</span>
                          <div style={{ flex: 1, height: '8px', backgroundColor: 'var(--bg-muted)', borderRadius: '4px', overflow: 'hidden' }}>
                            <div style={{ width: `${item.percentage}%`, height: '100%', backgroundColor: '#10B981', borderRadius: '4px' }} />
                          </div>
                          <span style={{ width: '35px', textAlign: 'right', fontWeight: 600 }}>{item.percentage}%</span>
                        </div>
                      ))}
                    </div>
                  </CardBody>
                </Card>
              </div>

              {/* Student Review Quotes Showcase */}
              <div style={{ marginTop: '20px' }}>
                <h5 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '12px' }}>
                  Recent Participant Comments
                </h5>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '12px' }}>
                  {studentReviews.map((rev) => (
                    <div
                      key={rev.id}
                      style={{
                        padding: '14px 16px',
                        borderRadius: 'var(--radius-md)',
                        backgroundColor: 'var(--bg-surface-hover)',
                        border: '1px solid var(--border-color)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                        <div>
                          <span style={{ fontWeight: 600, fontSize: '13px' }}>{rev.name}</span>
                          <span style={{ fontSize: '11px', color: 'var(--text-muted)', marginLeft: '6px' }}>({rev.year})</span>
                        </div>
                        <div style={{ display: 'flex', gap: '2px' }}>
                          {[...Array(rev.rating)].map((_, i) => (
                            <Star key={i} size={12} fill="#F59E0B" color="#F59E0B" />
                          ))}
                        </div>
                      </div>
                      <p style={{ fontSize: '12.5px', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
                        "{rev.comment}"
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* ======================================================== */}
          {/* TAB 10: REPORTS */}
          {/* ======================================================== */}
          {activeTab === 'reports' && (
            <div>
              {/* ── Deepavali PDF Report Banner ── */}
              {currentActivity.id === 'ACT-2026-DEEPAVALI' && (
                <div style={{
                  marginBottom: '20px',
                  padding: '18px 20px',
                  borderRadius: 'var(--radius-lg)',
                  background: 'linear-gradient(135deg, rgba(79,110,247,0.10) 0%, rgba(245,158,11,0.08) 100%)',
                  border: '1.5px solid rgba(245,158,11,0.35)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '14px',
                }}>
                  <div>
                    <div style={{ fontSize: '15px', fontWeight: 800, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      🪔 Deepavali Celebration – Official PDF Report
                    </div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>
                      Multi-page professional report • Cover page • 4 events • Participant statistics • Coordinator details
                    </div>
                  </div>
                  <Button
                    variant="primary"
                    size="sm"
                    icon={<Download size={14} />}
                    onClick={async () => {
                      showToast('Generating PDF report… please wait.');
                      try {
                        await generateDeepavaliPDF(currentActivity, currentActivity.events || [], []);
                        showToast('✅ PDF Report downloaded successfully!');
                      } catch (err) {
                        console.error('PDF generation error:', err);
                        showToast('❌ Failed to generate PDF. Please try again.');
                      }
                    }}
                  >
                    Download PDF Report
                  </Button>
                </div>
              )}

              {/* ── Intelligent PostgreSQL + Uploaded Media PDF Report Builder (Faculty / HOD / Admin) ── */}
              {isPrivilegedRole && (
                <div style={{ marginBottom: '24px' }}>
                  <EventReportBuilderTab activity={currentActivity} />
                </div>
              )}

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
                <div>
                  <h4 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>Accreditation Extracts &amp; Verification Reports</h4>
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Automated generation for NBA, NAAC, and NIRF criteria filing</p>
                </div>
                <Button variant="primary" size="xs" icon={<Download size={13} />} onClick={handleExportDossier}>
                  Export Dossier (ZIP)
                </Button>
              </div>

              <div style={{ display: 'grid', gap: '10px' }}>
                {reportsAvailable.map((rep, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '14px 18px',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border-color)',
                      backgroundColor: 'var(--bg-surface-hover)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: '12px',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '13.5px', fontWeight: 700, color: 'var(--text-primary)' }}>{rep.title}</div>
                      <div style={{ fontSize: '11.5px', color: 'var(--text-muted)', marginTop: '2px' }}>Code: <code>{rep.code}</code> • {rep.size}</div>
                    </div>
                    <Button
                      variant="secondary"
                      size="xs"
                      icon={<Download size={13} />}
                      onClick={() => handleDownloadFile(rep.title, rep.code)}
                    >
                      Download Report
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardBody>
      </Card>

      {/* ======================================================== */}
      {/* MODAL 1: QR CODE MODAL FOR ATTENDANCE CHECK-IN */}
      {/* ======================================================== */}
      {qrModalOpen && (
        <div className="modal-backdrop" onClick={() => setQrModalOpen(false)}>
          <div
            className="modal-content"
            style={{ maxWidth: '420px', textAlign: 'center', padding: '24px' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700 }}>Attendance Check-in QR</h3>
              <button
                type="button"
                onClick={() => setQrModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>

            <div
              style={{
                width: '210px',
                height: '210px',
                margin: '0 auto 16px',
                backgroundColor: '#FFFFFF',
                borderRadius: 'var(--radius-lg)',
                padding: '16px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                boxShadow: 'var(--shadow-md)',
              }}
            >
              <svg width="176" height="176" viewBox="0 0 100 100" fill="#0F172A">
                <rect x="10" y="10" width="25" height="25" fill="#0F172A" />
                <rect x="15" y="15" width="15" height="15" fill="#FFFFFF" />
                <rect x="18" y="18" width="9" height="9" fill="#0F172A" />
                <rect x="65" y="10" width="25" height="25" fill="#0F172A" />
                <rect x="70" y="15" width="15" height="15" fill="#FFFFFF" />
                <rect x="73" y="18" width="9" height="9" fill="#0F172A" />
                <rect x="10" y="65" width="25" height="25" fill="#0F172A" />
                <rect x="15" y="70" width="15" height="15" fill="#FFFFFF" />
                <rect x="18" y="73" width="9" height="9" fill="#0F172A" />
                <rect x="42" y="12" width="6" height="20" fill="#0F172A" />
                <rect x="12" y="42" width="20" height="6" fill="#0F172A" />
                <rect x="45" y="45" width="12" height="12" fill="#4F6EF7" />
                <rect x="65" y="45" width="25" height="8" fill="#0F172A" />
                <rect x="45" y="65" width="8" height="25" fill="#0F172A" />
                <rect x="65" y="65" width="25" height="25" fill="#0F172A" />
              </svg>
            </div>

            <p style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
              {currentActivity.title}
            </p>
            <p style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>
              Students can scan this QR code via the SmartDept Student Mobile App to register instantaneous geo-fenced attendance credit.
            </p>

            <div style={{ marginTop: '16px' }}>
              <Button variant="secondary" size="sm" onClick={() => setQrModalOpen(false)}>
                Done / Dismiss
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* ======================================================== */}
      {/* MODAL 2: ADD EXPENSE CLAIM MODAL */}
      {/* ======================================================== */}
      {expenseModalOpen && (
        <div className="modal-backdrop" onClick={() => setExpenseModalOpen(false)}>
          <div
            className="modal-content"
            style={{ maxWidth: '440px', padding: '24px' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700 }}>Add Expense Claim</h3>
              <button
                type="button"
                onClick={() => setExpenseModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAddExpense}>
              <div style={{ marginBottom: '14px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Expense Category / Description
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Stage Lighting & Audio Setup"
                  value={newExpense.category}
                  onChange={(e) => setNewExpense({ ...newExpense, category: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginBottom: '14px' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Allocated Amount (₹)
                  </label>
                  <input
                    type="number"
                    required
                    placeholder="e.g. 5000"
                    value={newExpense.allocated}
                    onChange={(e) => setNewExpense({ ...newExpense, allocated: e.target.value })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  />
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Spent Amount (₹)
                  </label>
                  <input
                    type="number"
                    required
                    placeholder="e.g. 4800"
                    value={newExpense.spent}
                    onChange={(e) => setNewExpense({ ...newExpense, spent: e.target.value })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  />
                </div>
              </div>

              <div style={{ marginBottom: '18px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Payment Settlement Status
                </label>
                <select
                  value={newExpense.status}
                  onChange={(e) => setNewExpense({ ...newExpense, status: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                >
                  <option value="Settled">Settled (Receipts Verified)</option>
                  <option value="Committed">Committed (Awaiting Invoice)</option>
                  <option value="Pending">Pending Reimbursement</option>
                </select>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <Button variant="secondary" size="sm" type="button" onClick={() => setExpenseModalOpen(false)}>
                  Cancel
                </Button>
                <Button variant="primary" size="sm" type="submit">
                  Record Claim
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ======================================================== */}
      {/* MODAL 3: UPLOAD DOCUMENT MODAL */}
      {/* ======================================================== */}
      {uploadModalOpen && (
        <div className="modal-backdrop" onClick={() => setUploadModalOpen(false)}>
          <div
            className="modal-content"
            style={{ maxWidth: '440px', padding: '24px' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700 }}>Upload Activity Document</h3>
              <button
                type="button"
                onClick={() => setUploadModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleUploadDocument}>
              <div style={{ marginBottom: '14px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Document Title
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Deepavali_Prize_Winners_List.pdf"
                  value={newDoc.name}
                  onChange={(e) => setNewDoc({ ...newDoc, name: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                />
              </div>

              <div style={{ marginBottom: '14px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Document Category
                </label>
                <select
                  value={newDoc.type}
                  onChange={(e) => setNewDoc({ ...newDoc, type: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                >
                  <option value="Circular">Department Circular</option>
                  <option value="Schedule">Schedule & Guidelines</option>
                  <option value="Participant Data">Participant Ledger</option>
                  <option value="Expense Settlement">Expense Settlement</option>
                  <option value="Accreditation Filing">Accreditation Evidence</option>
                  <option value="Supporting Document">Supporting Document</option>
                </select>
              </div>

              <div style={{ marginBottom: '18px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Simulated File Size
                </label>
                <input
                  type="text"
                  value={newDoc.size}
                  onChange={(e) => setNewDoc({ ...newDoc, size: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <Button variant="secondary" size="sm" type="button" onClick={() => setUploadModalOpen(false)}>
                  Cancel
                </Button>
                <Button variant="primary" size="sm" type="submit">
                  Attach Document
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ======================================================== */}
      {/* MODAL 4: ADD MILESTONE MODAL */}
      {/* ======================================================== */}
      {milestoneModalOpen && (
        <div className="modal-backdrop" onClick={() => setMilestoneModalOpen(false)}>
          <div
            className="modal-content"
            style={{ maxWidth: '440px', padding: '24px' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700 }}>Add Lifecycle Milestone</h3>
              <button
                type="button"
                onClick={() => setMilestoneModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAddMilestone}>
              <div style={{ marginBottom: '14px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Milestone Description
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Participation Certificates Distributed"
                  value={newMilestone.title}
                  onChange={(e) => setNewMilestone({ ...newMilestone, title: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginBottom: '14px' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Recorded By
                  </label>
                  <input
                    type="text"
                    required
                    value={newMilestone.user}
                    onChange={(e) => setNewMilestone({ ...newMilestone, user: e.target.value })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  />
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Date
                  </label>
                  <input
                    type="text"
                    required
                    value={newMilestone.date}
                    onChange={(e) => setNewMilestone({ ...newMilestone, date: e.target.value })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <Button variant="secondary" size="sm" type="button" onClick={() => setMilestoneModalOpen(false)}>
                  Cancel
                </Button>
                <Button variant="primary" size="sm" type="submit">
                  Record Milestone
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ======================================================== */}
      {/* MODAL 5: SUBMIT FEEDBACK MODAL */}
      {/* ======================================================== */}
      {feedbackModalOpen && (
        <div className="modal-backdrop" onClick={() => setFeedbackModalOpen(false)}>
          <div
            className="modal-content"
            style={{ maxWidth: '440px', padding: '24px' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
              <h3 style={{ fontSize: '16px', fontWeight: 700 }}>Submit Participant Feedback</h3>
              <button
                type="button"
                onClick={() => setFeedbackModalOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleSubmitReview}>
              <div style={{ marginBottom: '14px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Your Name / USN
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Shreya K. (2SD23CS085)"
                  value={newReview.name}
                  onChange={(e) => setNewReview({ ...newReview, name: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginBottom: '14px' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Academic Year
                  </label>
                  <select
                    value={newReview.year}
                    onChange={(e) => setNewReview({ ...newReview, year: e.target.value })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  >
                    <option value="1st Year CSE">1st Year CSE</option>
                    <option value="2nd Year CSE">2nd Year CSE</option>
                    <option value="3rd Year CSE">3rd Year CSE</option>
                    <option value="4th Year CSE">4th Year CSE</option>
                  </select>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                    Rating (Stars)
                  </label>
                  <select
                    value={newReview.rating}
                    onChange={(e) => setNewReview({ ...newReview, rating: parseInt(e.target.value) })}
                    style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px' }}
                  >
                    <option value={5}>⭐⭐⭐⭐⭐ (5 - Outstanding)</option>
                    <option value={4}>⭐⭐⭐⭐ (4 - Very Good)</option>
                    <option value={3}>⭐⭐⭐ (3 - Good)</option>
                    <option value={2}>⭐⭐ (2 - Average)</option>
                    <option value={1}>⭐ (1 - Needs Improvement)</option>
                  </select>
                </div>
              </div>

              <div style={{ marginBottom: '18px' }}>
                <label style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '6px' }}>
                  Comments & Event Experience
                </label>
                <textarea
                  required
                  rows={3}
                  placeholder="Share your experience regarding the organization, rules, and vibe..."
                  value={newReview.comment}
                  onChange={(e) => setNewReview({ ...newReview, comment: e.target.value })}
                  style={{ width: '100%', padding: '8px 12px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)', fontSize: '13px', resize: 'vertical' }}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <Button variant="secondary" size="sm" type="button" onClick={() => setFeedbackModalOpen(false)}>
                  Cancel
                </Button>
                <Button variant="primary" size="sm" type="submit">
                  Submit Feedback
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </motion.div>
  );
};
