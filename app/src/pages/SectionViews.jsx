import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Sparkles,
  Download,
  PlusCircle,
  MapPin,
  FileCode,
  FileCheck,
  Upload,
  DollarSign,
  QrCode,
  Users,
  Building2,
  Shield,
  ClipboardList,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  Check,
  ArrowRight,
  Filter,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Table } from '../components/ui/Table';
import { Input } from '../components/ui/Input';
import { AreaChartWidget } from '../components/charts/AreaChartWidget';
import { BarChartWidget } from '../components/charts/BarChartWidget';
import { ActivitiesPage } from './ActivitiesPage';
import { ApprovalsPage } from './ApprovalsPage';
import { AdminWorkflowConfigurator } from '../components/workflow/AdminWorkflowConfigurator';
import { StudentActivityPortal } from '../components/student/StudentActivityPortal';
import { RegistrationMonitoringView } from '../components/registrations/RegistrationMonitoringView';
import { AdminDirectoryAccounts } from '../components/admin/AdminDirectoryAccounts';
import { useDashboard } from '../contexts/DashboardContext';
import { useAuth } from '../contexts/AuthContext';
import { useCommandPalette } from '../contexts/CommandPaletteContext';
import { useSidebar } from '../contexts/SidebarContext';
import { dashboardApi, insightsApi, notificationsApi, usersApi } from '../api/client';

export const SectionViews = ({ activeSection }) => {
  const { summary, directory, refreshDashboard, refreshUnreadCount } = useDashboard();
  const { user } = useAuth();
  const { setIsNewActivityModalOpen } = useCommandPalette();
  const { setActiveNav } = useSidebar();

  const [usersList, setUsersList] = useState([]);
  const [newUser, setNewUser] = useState({
    name: '',
    email: '',
    role: 'STUDENT',
    department: 'Computer Science and Engineering',
    usn_or_employee_id: '',
  });
  const [newDept, setNewDept] = useState({ code: '', name: '', hod_name: '', annual_budget: 150000 });
  const [newRes, setNewRes] = useState({ name: '', resource_type: 'Venue', capacity: '100 Seats', status: 'Available' });
  const [newDoc, setNewDoc] = useState({ name: '', doc_type: 'Policy', size: '1.2 MB' });
  const [settingsForm, setSettingsForm] = useState({
    tier1_threshold: '2500',
    tier2_threshold: '15000',
    escalation_timeout_hours: '48',
    default_faculty_max_hours: '42',
    min_transition_minutes: '30',
    budget_warning_pct: '90',
    max_concurrent_activities: '3',
  });
  const [statusMsg, setStatusMsg] = useState('');

  // AI Insights & Conflict Engine state
  const [insightsOverview, setInsightsOverview] = useState(null);
  const [conflicts, setConflicts] = useState([]);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [insightsError, setInsightsError] = useState('');
  const [scanning, setScanning] = useState(false);
  const [conflictFilters, setConflictFilters] = useState({
    category: 'ALL',
    severity: 'ALL',
    status: 'ALL',
  });

  // Centralized Notifications state
  const [notifList, setNotifList] = useState([]);
  const [notifLoading, setNotifLoading] = useState(false);
  const [notifError, setNotifError] = useState('');
  const [notifFilters, setNotifFilters] = useState({
    unreadOnly: false,
    category: 'ALL',
  });

  const loadInsightsData = async (filters = conflictFilters) => {
    if (user?.role === 'STUDENT') return;
    setInsightsLoading(true);
    setInsightsError('');
    try {
      const [ov, list] = await Promise.all([
        insightsApi.getOverview(),
        insightsApi.listConflicts(filters),
      ]);
      setInsightsOverview(ov);
      setConflicts(Array.isArray(list) ? list : []);
    } catch (err) {
      setInsightsError(err.message || 'Failed to load conflict analytics.');
    } finally {
      setInsightsLoading(false);
    }
  };

  const loadNotificationsData = async (filters = notifFilters) => {
    setNotifLoading(true);
    setNotifError('');
    try {
      const rows = await notificationsApi.list(filters);
      setNotifList(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setNotifError(err.message || 'Failed to load notifications.');
    } finally {
      setNotifLoading(false);
    }
  };

  useEffect(() => {
    if (summary?.settings) {
      setSettingsForm({
        tier1_threshold: summary.settings.tier1_threshold || '2500',
        tier2_threshold: summary.settings.tier2_threshold || '15000',
        escalation_timeout_hours: summary.settings.escalation_timeout_hours || '48',
        default_faculty_max_hours: summary.settings.default_faculty_max_hours || '42',
        min_transition_minutes: summary.settings.min_transition_minutes || '30',
        budget_warning_pct: summary.settings.budget_warning_pct || '90',
        max_concurrent_activities: summary.settings.max_concurrent_activities || '3',
      });
    }
  }, [summary?.settings]);

  useEffect(() => {
    if (activeSection === 'user-management' && user?.role === 'ADMIN') {
      usersApi.list().then(setUsersList).catch(() => setUsersList([]));
    }
    if (activeSection === 'ai-insights' && user?.role && user.role !== 'STUDENT') {
      loadInsightsData(conflictFilters);
    }
    if (activeSection === 'notifications') {
      loadNotificationsData(notifFilters);
    }
  }, [activeSection, user?.role]);

  useEffect(() => {
    if (activeSection === 'ai-insights' && user?.role && user.role !== 'STUDENT') {
      loadInsightsData(conflictFilters);
    }
  }, [conflictFilters]);

  useEffect(() => {
    if (activeSection === 'notifications') {
      loadNotificationsData(notifFilters);
    }
  }, [notifFilters]);

  const notify = (msg) => {
    setStatusMsg(msg);
    setTimeout(() => setStatusMsg(''), 3500);
  };

  if (activeSection === 'explore-activities') return <StudentActivityPortal mode="explore" />;
  if (activeSection === 'my-registrations') return <StudentActivityPortal mode="registrations" />;
  if (activeSection === 'activity-registrations') return <RegistrationMonitoringView />;
  if (activeSection === 'activities') return <ActivitiesPage />;
  if (activeSection === 'approvals') return <ApprovalsPage />;

  const upcomingActivities = summary?.upcoming_activities || [];
  const attendanceSessions = summary?.attendance_sessions || [];
  const resources = summary?.resources || [];
  const budgetByCat = summary?.budget_by_category || [];
  const budgetSummary = summary?.budget_summary || { totalPool: 0, allocated: 0, spent: 0, remaining: 0, utilizationPct: 0 };
  const reports = summary?.reports || [];
  const monthlyTrend = summary?.monthly_trend || [];
  const notifications = summary?.notifications || [];
  const docs = summary?.documents || [];
  const aiInsights = summary?.ai_insights || [];
  const departments = summary?.departments || directory?.departments || [];
  const auditLogs = summary?.audit_logs || [];
  const students = directory?.students || [];
  const facultyList = directory?.faculty || [];

  // 3. CALENDAR SECTION
  if (activeSection === 'calendar') {
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Master Calendar</h1>
            <p className="page-subtitle">Live activity schedule & venue availability from PostgreSQL</p>
          </div>
          <Button variant="primary" size="sm" icon={<PlusCircle size={15} />} onClick={() => setIsNewActivityModalOpen(true)}>
            Schedule Event
          </Button>
        </div>

        <div className="dashboard-row-2col">
          <Card>
            <CardHeader title="Department Activities" subtitle="Persisted schedule in activities table" />
            <CardBody>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {upcomingActivities.map((act) => (
                  <div
                    key={act.id}
                    onClick={() => setActiveNav('activities')}
                    style={{
                      cursor: 'pointer',
                      padding: '12px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg-surface-hover)',
                      border: '1px solid var(--border-color)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '13px' }}>{act.title}</div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                        <MapPin size={11} style={{ display: 'inline' }} /> {act.venue} • {act.date}
                      </div>
                    </div>
                    <Badge status={act.status}>{act.status}</Badge>
                  </div>
                ))}
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Venue & Resource Matrix" subtitle="Real-time status from department_resources table" />
            <CardBody>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {resources.map((v) => (
                  <div key={v.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid var(--border-color-subtle)' }}>
                    <span style={{ fontSize: '13px', fontWeight: 500 }}>{v.name}</span>
                    <span style={{ fontSize: '12px', fontWeight: 600, color: v.status === 'Available' ? '#10B981' : '#F59E0B' }}>
                      {v.scheduleNote || v.status}
                    </span>
                  </div>
                ))}
              </div>
            </CardBody>
          </Card>
        </div>
      </motion.div>
    );
  }

  // 4. ATTENDANCE SECTION
  if (activeSection === 'attendance') {
    const attColumns = [
      { key: 'session', title: 'Session Name', render: (val) => <span style={{ fontWeight: 600 }}>{val}</span> },
      { key: 'date', title: 'Date' },
      { key: 'present', title: 'Attendance', render: (val, r) => `${val} / ${r.total} Students` },
      { key: 'rate', title: 'Sync Rate', render: (val) => <Badge status="completed">{val}</Badge> },
      { key: 'mode', title: 'Capture Mode' },
    ];

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Attendance Tracking & Verification</h1>
            <p className="page-subtitle">Session rosters stored in PostgreSQL attendance_sessions & attendance_records</p>
          </div>
          <Button variant="primary" size="sm" icon={<QrCode size={15} />} onClick={() => setActiveNav('activities')}>
            Open Activity Rosters
          </Button>
        </div>

        <Card>
          <CardHeader title="Recorded Session Attendance Rosters" subtitle="Live PostgreSQL tallies" />
          <CardBody style={{ padding: 0 }}>
            <Table columns={attColumns} data={attendanceSessions} keyField="id" emptyMessage="No attendance sessions recorded yet." />
          </CardBody>
        </Card>
      </motion.div>
    );
  }

  // 5. RESOURCES SECTION
  if (activeSection === 'resources') {
    const handleAddResource = async (e) => {
      e.preventDefault();
      if (!newRes.name.trim()) return;
      await dashboardApi.createResource(newRes);
      setNewRes({ name: '', resource_type: 'Venue', capacity: '100 Seats', status: 'Available' });
      await refreshDashboard();
      notify('Resource saved to PostgreSQL!');
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Resource Management</h1>
            <p className="page-subtitle">Auditoriums, lab benches, and compute clusters stored in PostgreSQL</p>
          </div>
        </div>

        {statusMsg && <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.1)', color: '#065F46', fontSize: '13px' }}>{statusMsg}</div>}

        {(user?.role === 'ADMIN' || user?.role === 'HOD' || user?.role === 'FACULTY') && (
          <Card style={{ marginBottom: '20px' }}>
            <CardHeader title="Register New Department Resource" subtitle="Persists directly to department_resources table" />
            <CardBody>
              <form onSubmit={handleAddResource} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr auto', gap: '10px', alignItems: 'end' }}>
                <Input label="Resource Name" placeholder="e.g. Smart Lab 5" value={newRes.name} onChange={(e) => setNewRes({ ...newRes, name: e.target.value })} required style={{ marginBottom: 0 }} />
                <Input label="Type" value={newRes.resource_type} onChange={(e) => setNewRes({ ...newRes, resource_type: e.target.value })} style={{ marginBottom: 0 }} />
                <Input label="Capacity" value={newRes.capacity} onChange={(e) => setNewRes({ ...newRes, capacity: e.target.value })} style={{ marginBottom: 0 }} />
                <Input label="Status" value={newRes.status} onChange={(e) => setNewRes({ ...newRes, status: e.target.value })} style={{ marginBottom: 0 }} />
                <Button type="submit" variant="primary" size="sm" icon={<PlusCircle size={14} />}>Add Asset</Button>
              </form>
            </CardBody>
          </Card>
        )}

        <div className="dashboard-row-equal">
          {resources.map((res) => (
            <Card key={res.id}>
              <CardBody>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '15px' }}>{res.name}</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>{res.type} • {res.capacity}</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '4px' }}>Manager: {res.lead}</div>
                  </div>
                  <Badge status={res.status === 'Available' ? 'approved' : res.status === 'In Use' ? 'ongoing' : 'pending'}>
                    {res.status}
                  </Badge>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      </motion.div>
    );
  }

  // 6. BUDGET SECTION
  if (activeSection === 'budget') {
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Budget Allocation & Expenditures</h1>
            <p className="page-subtitle">Aggregated directly from PostgreSQL activities & activity_budget_items</p>
          </div>
          <Button variant="primary" size="sm" icon={<DollarSign size={15} />} onClick={() => setActiveNav('activities')}>
            Manage Activity Budgets
          </Button>
        </div>

        <div className="dashboard-row-2col">
          <Card>
            <CardHeader title="Budget Utilization by Category" subtitle="Allocated vs Spent (PostgreSQL)" />
            <CardBody>
              <BarChartWidget
                data={budgetByCat}
                xKey="category"
                bars={[
                  { key: 'allocated', name: 'Allocated (₹)', color: '#4F6EF7' },
                  { key: 'spent', name: 'Spent (₹)', color: '#10B981' },
                ]}
                height={260}
              />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Institutional Fiscal Summary" subtitle="Calculated across department grants" />
            <CardBody>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Total Department Annual Pool</div>
                  <div style={{ fontSize: '28px', fontWeight: 800, color: 'var(--text-primary)' }}>₹{Number(budgetSummary.totalPool || 0).toLocaleString()}</div>
                </div>
                <div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Total Activity Expenditure</div>
                  <div style={{ fontSize: '22px', fontWeight: 700, color: '#10B981' }}>
                    ₹{Number(budgetSummary.spent || 0).toLocaleString()} ({budgetSummary.utilizationPct}%)
                  </div>
                </div>
                <div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Remaining Reserve</div>
                  <div style={{ fontSize: '20px', fontWeight: 700, color: '#4F6EF7' }}>₹{Number(budgetSummary.remaining || 0).toLocaleString()}</div>
                </div>
              </div>
            </CardBody>
          </Card>
        </div>
      </motion.div>
    );
  }

  // 7. REPORTS SECTION
  if (activeSection === 'reports') {
    const handleDownloadReport = (rep) => {
      const content = `SMARTDEPT POSTGRESQL REPORT\nTitle: ${rep.title}\nCode: ${rep.code}\nType: ${rep.type}\nGenerated: ${new Date().toLocaleString()}\n`;
      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${rep.code || 'report'}.txt`;
      a.click();
      URL.revokeObjectURL(url);
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Compliance & Accreditation Reports</h1>
            <p className="page-subtitle">Reports stored in PostgreSQL activity_documents (is_report=true)</p>
          </div>
          <Button variant="primary" size="sm" onClick={() => setActiveNav('activities')}>
            Open Activity PDF Generator
          </Button>
        </div>

        <div style={{ display: 'grid', gap: '12px' }}>
          {reports.map((rep) => (
            <Card key={rep.id}>
              <CardBody>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <div style={{ width: '40px', height: '40px', borderRadius: 'var(--radius-md)', backgroundColor: 'rgba(79, 110, 247, 0.1)', color: '#4F6EF7', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      <FileCheck size={20} />
                    </div>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: '14px' }}>{rep.title}</div>
                      <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Code: {rep.code} • {rep.type} • {rep.format}</div>
                    </div>
                  </div>
                  <Button variant="secondary" size="sm" icon={<Download size={14} />} onClick={() => handleDownloadReport(rep)}>
                    Download Report
                  </Button>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      </motion.div>
    );
  }

  // 8. ANALYTICS SECTION
  if (activeSection === 'analytics') {
    const facultyColumns = [
      {
        key: 'slNo',
        title: 'Sl. No.',
        width: '70px',
        render: (_, __, idx) => <span style={{ fontWeight: 600, color: 'var(--text-muted)' }}>{idx + 1}</span>,
      },
      {
        key: 'name',
        title: 'Faculty Name',
        render: (val, row) => (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</span>
            {row.is_hod && <Badge status="approved">HOD</Badge>}
          </div>
        ),
      },
      { key: 'designation', title: 'Designation' },
      { key: 'employee_id', title: 'Employee ID', render: (v) => <code>{v}</code> },
    ];

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Analytics & Faculty Directory</h1>
            <p className="page-subtitle">Live participation metrics and official CSE faculty directory from PostgreSQL</p>
          </div>
        </div>

        <div className="dashboard-row-2col" style={{ marginBottom: 'var(--space-5)' }}>
          <Card>
            <CardHeader title="Activity Schedule Trend" subtitle="Activities per month in PostgreSQL" />
            <CardBody>
              <AreaChartWidget
                data={monthlyTrend}
                xKey="month"
                series={[
                  { key: 'activities', name: 'Activities', color: '#4F6EF7' },
                  { key: 'approved', name: 'Approved', color: '#10B981' },
                ]}
                height={260}
              />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Department Student Strength" subtitle="Synced from students table" />
            <CardBody>
              <BarChartWidget
                data={departments.map((d) => ({ category: d.code, count: d.student_count }))}
                xKey="category"
                bars={[{ key: 'count', name: 'Students', color: '#8B5CF6' }]}
                height={260}
              />
            </CardBody>
          </Card>
        </div>

        <Card>
          <CardHeader
            title={`CSE Faculty Directory (${facultyList.length})`}
            subtitle="Official Department of Computer Science & Engineering faculty roster stored in PostgreSQL"
          />
          <CardBody style={{ padding: 0 }}>
            <Table columns={facultyColumns} data={facultyList} keyField="id" emptyMessage="No faculty records found." />
          </CardBody>
        </Card>
      </motion.div>
    );
  }

  // 9. NOTIFICATIONS SECTION
  if (activeSection === 'notifications') {
    const displayedNotifs = notifList.length > 0 || !notifLoading ? notifList : notifications;
    const unreadInList = displayedNotifs.filter((n) => !n.isRead).length;

    const handleMarkOneRead = async (id) => {
      try {
        await notificationsApi.markRead(id);
        setNotifList((prev) => prev.map((n) => (n.id === id ? { ...n, isRead: true } : n)));
        await refreshUnreadCount();
        await refreshDashboard();
      } catch (err) {
        notify(`Error: ${err.message}`);
      }
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Centralized Notification Center</h1>
            <p className="page-subtitle">
              Role-scoped operational alerts & schedule updates from PostgreSQL ({unreadInList} unread)
            </p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <Button
              variant="outline"
              size="sm"
              icon={<RefreshCw size={14} />}
              onClick={() => loadNotificationsData(notifFilters)}
            >
              Refresh
            </Button>
            <Button
              variant="secondary"
              size="sm"
              icon={<Check size={14} />}
              onClick={async () => {
                await notificationsApi.markAllRead();
                await loadNotificationsData(notifFilters);
                await refreshUnreadCount();
                await refreshDashboard();
                notify('All notifications marked as read.');
              }}
            >
              Mark All Read
            </Button>
          </div>
        </div>

        {statusMsg && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px' }}>
            {statusMsg}
          </div>
        )}
        {notifError && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px' }}>
            {notifError}
          </div>
        )}

        <Card style={{ marginBottom: '16px' }}>
          <CardBody>
            <div style={{ display: 'flex', gap: '12px', alignItems: 'center', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 600, color: 'var(--text-muted)' }}>
                <Filter size={14} /> Filters:
              </div>
              <Button
                variant={!notifFilters.unreadOnly ? 'primary' : 'outline'}
                size="xs"
                onClick={() => setNotifFilters({ ...notifFilters, unreadOnly: false })}
              >
                All Alerts
              </Button>
              <Button
                variant={notifFilters.unreadOnly ? 'primary' : 'outline'}
                size="xs"
                onClick={() => setNotifFilters({ ...notifFilters, unreadOnly: true })}
              >
                Unread Only
              </Button>
              <select
                className="form-input"
                style={{ width: 'auto', minWidth: '170px', padding: '6px 10px', fontSize: '12px' }}
                value={notifFilters.category}
                onChange={(e) => setNotifFilters({ ...notifFilters, category: e.target.value })}
              >
                <option value="ALL">All Categories</option>
                <option value="VENUE">Venue</option>
                <option value="FACULTY">Faculty</option>
                <option value="SCHEDULING">Scheduling</option>
                <option value="RESOURCE">Resource</option>
                <option value="BUDGET">Budget</option>
                <option value="APPROVAL">Approval</option>
                <option value="PARTICIPATION">Participation</option>
                <option value="SCHEDULE">Schedule Changes</option>
              </select>
            </div>
          </CardBody>
        </Card>

        {notifLoading && displayedNotifs.length === 0 ? (
          <Card><CardBody><div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>Loading notifications from PostgreSQL...</div></CardBody></Card>
        ) : displayedNotifs.length === 0 ? (
          <Card>
            <CardBody>
              <div style={{ padding: '28px', textAlign: 'center' }}>
                <CheckCircle2 size={28} color="#10B981" style={{ margin: '0 auto 8px' }} />
                <div style={{ fontWeight: 600, fontSize: '14px' }}>You are all caught up</div>
                <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>
                  No matching notifications for your current filter.
                </div>
              </div>
            </CardBody>
          </Card>
        ) : (
          <div style={{ display: 'grid', gap: '12px' }}>
            {displayedNotifs.map((n) => (
              <Card
                key={n.id}
                style={{
                  borderLeft: !n.isRead ? '3px solid var(--color-brand-primary)' : undefined,
                  opacity: n.isRead ? 0.84 : 1,
                }}
              >
                <CardBody>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '14px', flexWrap: 'wrap' }}>
                    <div style={{ flex: 1, minWidth: '240px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                        <span style={{ fontWeight: 700, fontSize: '14px', color: 'var(--text-primary)' }}>{n.title}</span>
                        {n.severity && (
                          <Badge status={n.severity === 'CRITICAL' || n.severity === 'HIGH' ? 'rejected' : n.severity === 'MEDIUM' ? 'pending' : 'scheduled'}>
                            {n.severity}
                          </Badge>
                        )}
                        {n.category && (
                          <span className="badge" style={{ fontSize: '11px', backgroundColor: 'var(--bg-surface-hover)', color: 'var(--text-secondary)' }}>
                            {n.category}
                          </span>
                        )}
                        <Badge status={n.isRead ? 'approved' : 'pending'}>
                          {n.isRead ? 'Read' : 'Unread'}
                        </Badge>
                      </div>
                      <div style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.45 }}>
                        {n.message || n.desc}
                      </div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '6px' }}>
                        {n.time}
                        {n.relatedActivityId ? ` • Activity: ${n.relatedActivityId}` : ''}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                      {!n.isRead && (
                        <Button variant="outline" size="xs" icon={<Check size={12} />} onClick={() => handleMarkOneRead(n.id)}>
                          Mark Read
                        </Button>
                      )}
                      {n.actionDestination && (
                        <Button
                          variant="secondary"
                          size="xs"
                          icon={<ArrowRight size={12} />}
                          onClick={async () => {
                            if (!n.isRead) await handleMarkOneRead(n.id);
                            setActiveNav(n.actionDestination);
                          }}
                        >
                          Open
                        </Button>
                      )}
                    </div>
                  </div>
                </CardBody>
              </Card>
            ))}
          </div>
        )}
      </motion.div>
    );
  }

  // 10. DOCUMENTS SECTION
  if (activeSection === 'documents') {
    const handleAddDoc = async (e) => {
      e.preventDefault();
      if (!newDoc.name.trim()) return;
      await dashboardApi.createDocument(newDoc);
      setNewDoc({ name: '', doc_type: 'Policy', size: '1.2 MB' });
      await refreshDashboard();
      notify('Document saved to PostgreSQL!');
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Document Vault</h1>
            <p className="page-subtitle">Stored in PostgreSQL activity_documents table</p>
          </div>
        </div>

        {statusMsg && <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.1)', color: '#065F46', fontSize: '13px' }}>{statusMsg}</div>}

        <Card style={{ marginBottom: '20px' }}>
          <CardHeader title="Upload / Register Vault Document" subtitle="Persists directly to PostgreSQL" />
          <CardBody>
            <form onSubmit={handleAddDoc} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr auto', gap: '10px', alignItems: 'end' }}>
              <Input label="Document File Name" placeholder="e.g. CSE_Circular_2026.pdf" value={newDoc.name} onChange={(e) => setNewDoc({ ...newDoc, name: e.target.value })} required style={{ marginBottom: 0 }} />
              <Input label="Category" value={newDoc.doc_type} onChange={(e) => setNewDoc({ ...newDoc, doc_type: e.target.value })} style={{ marginBottom: 0 }} />
              <Input label="Size" value={newDoc.size} onChange={(e) => setNewDoc({ ...newDoc, size: e.target.value })} style={{ marginBottom: 0 }} />
              <Button type="submit" variant="primary" size="sm" icon={<Upload size={14} />}>Save Document</Button>
            </form>
          </CardBody>
        </Card>

        <div style={{ display: 'grid', gap: '10px' }}>
          {docs.map((doc) => (
            <Card key={doc.id}>
              <CardBody>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <FileCode size={20} color="#4F6EF7" />
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '13px' }}>{doc.name}</div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{doc.category} • {doc.size} • {doc.date}</div>
                    </div>
                  </div>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      </motion.div>
    );
  }

  // 11. AI INSIGHTS & CONFLICT DETECTION SECTION
  if (activeSection === 'ai-insights') {
    if (user?.role === 'STUDENT') {
      return (
        <Card>
          <CardBody>
            <div style={{ padding: '24px', textAlign: 'center' }}>
              <div style={{ fontWeight: 700, fontSize: '15px', marginBottom: '6px' }}>Department Intelligence Restricted</div>
              <div style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
                Internal operational conflict analytics are limited to Faculty, HOD, and Admin portals. Check Notifications for alerts about your registered events.
              </div>
              <Button variant="primary" size="sm" onClick={() => setActiveNav('notifications')}>
                Go to Notifications
              </Button>
            </div>
          </CardBody>
        </Card>
      );
    }

    const sevCounts = insightsOverview?.by_severity || { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };
    const catCounts = insightsOverview?.by_category || {};

    const handleTriggerScan = async () => {
      setScanning(true);
      setInsightsError('');
      try {
        const res = await insightsApi.runScan();
        await loadInsightsData(conflictFilters);
        await refreshDashboard();
        await refreshUnreadCount();
        notify(`PostgreSQL scan complete: ${res.total_detected} active conflict(s), ${res.newly_created} new, ${res.auto_resolved} auto-resolved.`);
      } catch (err) {
        setInsightsError(err.message || 'Conflict scan failed.');
      } finally {
        setScanning(false);
      }
    };

    const handleStatusAction = async (conflictId, targetStatus) => {
      setInsightsError('');
      try {
        await insightsApi.updateStatus(conflictId, targetStatus);
        await loadInsightsData(conflictFilters);
        await refreshDashboard();
        notify(`Conflict updated to '${targetStatus}'.`);
      } catch (err) {
        setInsightsError(err.message || `Cannot update conflict to ${targetStatus}.`);
      }
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Operational Intelligence & Conflict Detection</h1>
            <p className="page-subtitle">
              {insightsOverview?.intelligence_mode || 'Rule-Based Operational Analytics (Deterministic)'}
              {insightsOverview?.last_scan_at ? ` • Last checked: ${new Date(insightsOverview.last_scan_at).toLocaleString()}` : ''}
            </p>
          </div>
          <Button
            variant="primary"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={handleTriggerScan}
            disabled={scanning}
          >
            {scanning ? 'Scanning PostgreSQL...' : 'Recalculate from PostgreSQL'}
          </Button>
        </div>

        {statusMsg && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px' }}>
            {statusMsg}
          </div>
        )}
        {insightsError && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px' }}>
            {insightsError}
          </div>
        )}

        {/* 10 KPI Summary Metrics */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '12px', marginBottom: '16px' }}>
          {[
            { label: 'Active Conflicts', val: insightsOverview?.open_count ?? 0, color: '#4F6EF7' },
            { label: 'Critical', val: sevCounts.CRITICAL ?? 0, color: '#DC2626' },
            { label: 'High Priority', val: sevCounts.HIGH ?? 0, color: '#EA580C' },
            { label: 'Medium Priority', val: sevCounts.MEDIUM ?? 0, color: '#D97706' },
            { label: 'Low Priority', val: sevCounts.LOW ?? 0, color: '#2563EB' },
            { label: 'Resolved', val: insightsOverview?.resolved_count ?? 0, color: '#10B981' },
            { label: 'Venue', val: catCounts.VENUE ?? 0, color: '#8B5CF6' },
            { label: 'Faculty Workload', val: catCounts.FACULTY ?? 0, color: '#EC4899' },
            { label: 'Budget / Approval', val: (catCounts.BUDGET ?? 0) + (catCounts.APPROVAL ?? 0), color: '#F59E0B' },
            { label: 'Resource / Reg.', val: (catCounts.RESOURCE ?? 0) + (catCounts.PARTICIPATION ?? 0) + (catCounts.SCHEDULING ?? 0), color: '#0EA5E9' },
          ].map((m) => (
            <Card key={m.label}>
              <CardBody style={{ padding: '12px 14px' }}>
                <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>{m.label}</div>
                <div style={{ fontSize: '22px', fontWeight: 700, color: m.color, marginTop: '4px' }}>{m.val}</div>
              </CardBody>
            </Card>
          ))}
        </div>

        {/* Category / Severity / Status Filters */}
        <Card style={{ marginBottom: '16px' }}>
          <CardBody>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '10px', alignItems: 'end' }}>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Category</label>
                <select
                  className="form-input"
                  value={conflictFilters.category}
                  onChange={(e) => setConflictFilters({ ...conflictFilters, category: e.target.value })}
                >
                  <option value="ALL">All Categories</option>
                  <option value="VENUE">Venue</option>
                  <option value="FACULTY">Faculty Workload / Schedule</option>
                  <option value="SCHEDULING">Event Scheduling</option>
                  <option value="RESOURCE">Resource Allocation</option>
                  <option value="BUDGET">Budget Monitoring</option>
                  <option value="APPROVAL">Approval Workflow</option>
                  <option value="PARTICIPATION">Student Registration</option>
                </select>
              </div>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Severity</label>
                <select
                  className="form-input"
                  value={conflictFilters.severity}
                  onChange={(e) => setConflictFilters({ ...conflictFilters, severity: e.target.value })}
                >
                  <option value="ALL">All Severities</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="HIGH">High</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="LOW">Low</option>
                </select>
              </div>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Status</label>
                <select
                  className="form-input"
                  value={conflictFilters.status}
                  onChange={(e) => setConflictFilters({ ...conflictFilters, status: e.target.value })}
                >
                  <option value="ALL">All Statuses</option>
                  <option value="Open">Open</option>
                  <option value="Acknowledged">Acknowledged</option>
                  <option value="Resolved">Resolved</option>
                  <option value="Dismissed">Dismissed</option>
                </select>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setConflictFilters({ category: 'ALL', severity: 'ALL', status: 'ALL' })}
              >
                Reset Filters
              </Button>
            </div>
          </CardBody>
        </Card>

        {insightsLoading && conflicts.length === 0 ? (
          <Card><CardBody><div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>Analyzing PostgreSQL department records...</div></CardBody></Card>
        ) : conflicts.length === 0 ? (
          <Card>
            <CardBody>
              <div style={{ padding: '32px', textAlign: 'center' }}>
                <CheckCircle2 size={32} color="#10B981" style={{ margin: '0 auto 10px' }} />
                <div style={{ fontWeight: 700, fontSize: '15px', color: 'var(--text-primary)' }}>
                  No Operational Conflicts Detected
                </div>
                <div style={{ fontSize: '13px', color: 'var(--text-muted)', marginTop: '4px' }}>
                  All checked schedules, venues, faculty workloads, resources, budgets, and registrations pass current rules.
                </div>
              </div>
            </CardBody>
          </Card>
        ) : (
          <div style={{ display: 'grid', gap: '14px' }}>
            {conflicts.map((c) => {
              const sevColor =
                c.severity === 'CRITICAL' ? '#DC2626' : c.severity === 'HIGH' ? '#EA580C' : c.severity === 'MEDIUM' ? '#D97706' : '#2563EB';
              const isDone = c.status === 'Resolved' || c.status === 'Dismissed';
              return (
                <Card key={c.id} style={{ borderLeft: `4px solid ${sevColor}` }}>
                  <CardBody>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap', marginBottom: '10px' }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                          <code style={{ fontSize: '11px', fontWeight: 700 }}>{c.conflict_code}</code>
                          <Badge status={c.severity === 'CRITICAL' || c.severity === 'HIGH' ? 'rejected' : c.severity === 'MEDIUM' ? 'pending' : 'scheduled'}>
                            {c.severity}
                          </Badge>
                          <span className="badge" style={{ fontSize: '11px', backgroundColor: 'rgba(139,92,246,0.12)', color: '#7C3AED' }}>
                            {c.conflict_type}
                          </span>
                          <Badge status={c.status === 'Resolved' ? 'approved' : c.status === 'Dismissed' ? 'completed' : 'pending'}>
                            {c.status}
                          </Badge>
                        </div>
                        <h3 style={{ fontSize: '15px', fontWeight: 700, color: 'var(--text-primary)' }}>{c.title}</h3>
                      </div>

                      <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                        {c.affected_activity_ids?.length > 0 && (
                          <Button variant="outline" size="xs" onClick={() => setActiveNav('activities')}>
                            Inspect Activity
                          </Button>
                        )}
                        {!isDone && c.status !== 'Acknowledged' && (
                          <Button variant="secondary" size="xs" onClick={() => handleStatusAction(c.id, 'Acknowledged')}>
                            Acknowledge
                          </Button>
                        )}
                        {c.status !== 'Resolved' && (
                          <Button variant="primary" size="xs" onClick={() => handleStatusAction(c.id, 'Resolved')}>
                            Verify & Resolve
                          </Button>
                        )}
                        {(user?.role === 'HOD' || user?.role === 'ADMIN') && !isDone && (
                          <Button variant="ghost" size="xs" onClick={() => handleStatusAction(c.id, 'Dismissed')}>
                            Dismiss
                          </Button>
                        )}
                      </div>
                    </div>

                    <p style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: '10px' }}>
                      {c.description}
                    </p>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '10px', padding: '10px 12px', borderRadius: 'var(--radius-md)', backgroundColor: 'var(--bg-surface-hover)', fontSize: '12px', marginBottom: '8px' }}>
                      <div>
                        <strong style={{ color: 'var(--text-primary)' }}>Why it matters: </strong>
                        <span style={{ color: 'var(--text-secondary)' }}>{c.explanation || 'Operational constraint violation detected from PostgreSQL records.'}</span>
                      </div>
                      <div>
                        <strong style={{ color: 'var(--text-primary)' }}>Recommended Action: </strong>
                        <span style={{ color: 'var(--text-secondary)' }}>{c.recommended_action}</span>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap', fontSize: '11px', color: 'var(--text-muted)' }}>
                      <span>Source: <strong>{c.detection_source}</strong></span>
                      {c.affected_entity_name && <span>Entity: <strong>{c.affected_entity_name}</strong></span>}
                      {c.affected_activity_ids?.length > 0 && <span>Activities: <code>{c.affected_activity_ids.join(', ')}</code></span>}
                      {c.detected_at && <span>Detected: {new Date(c.detected_at).toLocaleString()}</span>}
                    </div>
                  </CardBody>
                </Card>
              );
            })}
          </div>
        )}
      </motion.div>
    );
  }

  // 12. ADMIN: USER MANAGEMENT
  if (activeSection === 'user-management') {
    const handleCreateUser = async (e) => {
      e.preventDefault();
      if (!newUser.name || !newUser.email) return;
      try {
        await usersApi.create(newUser);
        const refreshed = await usersApi.list();
        setUsersList(refreshed);
        setNewUser({ name: '', email: '', role: 'STUDENT', department: 'Computer Science and Engineering', usn_or_employee_id: '' });
        await refreshDashboard();
        notify('User account created in PostgreSQL!');
      } catch (err) {
        notify(`Error: ${err.message}`);
      }
    };

    const userCols = [
      { key: 'name', title: 'Name', render: (v, r) => <div><strong>{v}</strong><div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{r.email}</div></div> },
      { key: 'role', title: 'Role', render: (v) => <span className="badge badge-primary">{v}</span> },
      { key: 'usn_or_employee_id', title: 'USN / Emp ID' },
      { key: 'department', title: 'Department' },
      { key: 'is_active', title: 'Status', render: (v) => <Badge status={v ? 'approved' : 'rejected'}>{v ? 'Active' : 'Inactive'}</Badge> },
    ];

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">User & Identity Management</h1>
            <p className="page-subtitle">PostgreSQL users, students ({students.length}), and faculty ({facultyList.length})</p>
          </div>
          <Button variant="secondary" size="sm" icon={<RefreshCw size={14} />} onClick={() => usersApi.list().then(setUsersList)}>Refresh</Button>
        </div>

        {statusMsg && <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(79,110,247,0.1)', color: 'var(--color-brand-primary)', fontSize: '13px' }}>{statusMsg}</div>}

        <AdminDirectoryAccounts
          onDirectoryChanged={() => {
            usersApi.list().then(setUsersList).catch(() => {});
            refreshDashboard();
          }}
        />

        <Card style={{ marginBottom: '20px' }}>
          <CardHeader title="Create New Login User" subtitle="Automatically provisions Student/Faculty/Admin profile in PostgreSQL" />
          <CardBody>
            <form onSubmit={handleCreateUser} style={{ display: 'grid', gridTemplateColumns: '1.5fr 1.5fr 1fr 1fr auto', gap: '10px', alignItems: 'end' }}>
              <Input label="Full Name" value={newUser.name} onChange={(e) => setNewUser({ ...newUser, name: e.target.value })} required style={{ marginBottom: 0 }} />
              <Input label="Email" type="email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} required style={{ marginBottom: 0 }} />
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label className="form-label">Role</label>
                <select className="form-input" value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}>
                  <option value="STUDENT">STUDENT</option>
                  <option value="FACULTY">FACULTY</option>
                  <option value="HOD">HOD</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
              </div>
              <Input label="USN / Emp ID" value={newUser.usn_or_employee_id} onChange={(e) => setNewUser({ ...newUser, usn_or_employee_id: e.target.value })} style={{ marginBottom: 0 }} />
              <Button type="submit" variant="primary" size="sm">Create User</Button>
            </form>
          </CardBody>
        </Card>

        <Card style={{ marginBottom: '20px' }}>
          <CardHeader title="Authenticated User Accounts" subtitle="Live rows from PostgreSQL users table" />
          <CardBody style={{ padding: 0 }}>
            <Table columns={userCols} data={usersList} keyField="id" emptyMessage="Admin role required or no users found." />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title={`CSE Faculty Directory (${facultyList.length})`} subtitle="Official department faculty & designations from PostgreSQL faculty table" />
          <CardBody style={{ padding: 0 }}>
            <Table
              columns={[
                { key: 'slNo', title: 'Sl. No.', width: '70px', render: (_, __, idx) => idx + 1 },
                { key: 'name', title: 'Faculty Name', render: (v, r) => <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><strong>{v}</strong>{r.is_hod && <Badge status="approved">HOD</Badge>}</div> },
                { key: 'designation', title: 'Designation' },
                { key: 'employee_id', title: 'Employee ID' },
              ]}
              data={facultyList}
              keyField="id"
              emptyMessage="No faculty records found."
            />
          </CardBody>
        </Card>
      </motion.div>
    );
  }

  // 13. ADMIN: DEPARTMENT MANAGEMENT
  if (activeSection === 'department-management') {
    const handleCreateDept = async (e) => {
      e.preventDefault();
      if (!newDept.code || !newDept.name) return;
      try {
        await dashboardApi.createDepartment(newDept);
        setNewDept({ code: '', name: '', hod_name: '', annual_budget: 150000 });
        await refreshDashboard();
        notify('Department created in PostgreSQL!');
      } catch (err) {
        notify(`Error: ${err.message}`);
      }
    };

    const deptCols = [
      { key: 'code', title: 'Code', render: (v) => <span className="badge badge-primary">{v}</span> },
      { key: 'name', title: 'Department Name', render: (v) => <strong>{v}</strong> },
      { key: 'hod_name', title: 'Head of Department' },
      { key: 'student_count', title: 'Students' },
      { key: 'faculty_count', title: 'Faculty' },
      { key: 'activity_count', title: 'Activities' },
      { key: 'annual_budget', title: 'Annual Budget', render: (v) => `₹${Number(v || 0).toLocaleString()}` },
    ];

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Management</h1>
            <p className="page-subtitle">Manage academic departments in PostgreSQL</p>
          </div>
        </div>

        {statusMsg && <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.1)', color: '#065F46', fontSize: '13px' }}>{statusMsg}</div>}

        <Card style={{ marginBottom: '20px' }}>
          <CardHeader title="Add Department" subtitle="Persists to PostgreSQL departments table" />
          <CardBody>
            <form onSubmit={handleCreateDept} style={{ display: 'grid', gridTemplateColumns: '0.8fr 2fr 1.5fr 1fr auto', gap: '10px', alignItems: 'end' }}>
              <Input label="Code" placeholder="e.g. MECH" value={newDept.code} onChange={(e) => setNewDept({ ...newDept, code: e.target.value })} required style={{ marginBottom: 0 }} />
              <Input label="Department Name" placeholder="e.g. Mechanical Engineering" value={newDept.name} onChange={(e) => setNewDept({ ...newDept, name: e.target.value })} required style={{ marginBottom: 0 }} />
              <Input label="HOD Name" placeholder="e.g. Dr. R. Patil" value={newDept.hod_name} onChange={(e) => setNewDept({ ...newDept, hod_name: e.target.value })} style={{ marginBottom: 0 }} />
              <Input label="Annual Budget (₹)" type="number" value={newDept.annual_budget} onChange={(e) => setNewDept({ ...newDept, annual_budget: parseInt(e.target.value, 10) || 0 })} style={{ marginBottom: 0 }} />
              <Button type="submit" variant="primary" size="sm">Add Dept</Button>
            </form>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: 0 }}>
            <Table columns={deptCols} data={departments} keyField="id" />
          </CardBody>
        </Card>
      </motion.div>
    );
  }

  // 14. ADMIN: ROLE MANAGEMENT / SYSTEM CONFIGURATION
  if (activeSection === 'role-management' || activeSection === 'system-configuration') {
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">
              {activeSection === 'role-management' ? 'Role & Access Control Matrix' : 'System Configuration & Workflow Rules'}
            </h1>
            <p className="page-subtitle">Roles come exclusively from PostgreSQL users.role; rules persist in workflow_rules</p>
          </div>
        </div>
        <AdminWorkflowConfigurator />
      </motion.div>
    );
  }

  // 15. ADMIN: AUDIT LOGS
  if (activeSection === 'audit-logs') {
    const auditCols = [
      { key: 'id', title: 'Log ID' },
      { key: 'user', title: 'Actor' },
      { key: 'action', title: 'Action', render: (v) => <strong>{v}</strong> },
      { key: 'details', title: 'Details' },
      { key: 'time', title: 'Time' },
      { key: 'status', title: 'Status', render: (v) => <Badge status={v}>{v}</Badge> },
    ];
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Immutable Security & Audit Logs</h1>
            <p className="page-subtitle">Live audit trail stored in PostgreSQL audit_logs table</p>
          </div>
        </div>
        <Card>
          <CardBody style={{ padding: 0 }}>
            <Table columns={auditCols} data={auditLogs} keyField="id" emptyMessage="No audit records found." />
          </CardBody>
        </Card>
      </motion.div>
    );
  }

  // 16. SETTINGS SECTION
  if (activeSection === 'settings') {
    const handleSaveSettings = async () => {
      await dashboardApi.updateSettings(settingsForm);
      await refreshDashboard();
      notify('Settings saved to PostgreSQL system_settings table!');
    };

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">Department Settings & Policies</h1>
            <p className="page-subtitle">Approval thresholds persisted in PostgreSQL system_settings</p>
          </div>
          <Button variant="primary" size="sm" onClick={handleSaveSettings}>
            Save Preferences
          </Button>
        </div>

        {statusMsg && <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.1)', color: '#065F46', fontSize: '13px' }}>{statusMsg}</div>}

        <div className="dashboard-row-equal">
          <Card>
            <CardHeader title="Approval Routing Thresholds" subtitle="Persisted in PostgreSQL" />
            <CardBody>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <Input
                  label="Tier 1 Threshold (₹)"
                  value={settingsForm.tier1_threshold}
                  onChange={(e) => setSettingsForm({ ...settingsForm, tier1_threshold: e.target.value })}
                  helperText="Requests under this amount require single-level approval"
                />
                <Input
                  label="Tier 2 Threshold (₹)"
                  value={settingsForm.tier2_threshold}
                  onChange={(e) => setSettingsForm({ ...settingsForm, tier2_threshold: e.target.value })}
                  helperText="Requests over this amount require direct HOD clearance"
                />
                <Input
                  label="Escalation Timeout (Hours)"
                  value={settingsForm.escalation_timeout_hours}
                  onChange={(e) => setSettingsForm({ ...settingsForm, escalation_timeout_hours: e.target.value })}
                  helperText="Unanswered requests auto-escalate after this duration"
                />
                <Input
                  label="Default Faculty Weekly Limit (Hours)"
                  value={settingsForm.default_faculty_max_hours}
                  onChange={(e) => setSettingsForm({ ...settingsForm, default_faculty_max_hours: e.target.value })}
                  helperText="Conflict threshold when faculty workload exceeds this ceiling"
                />
                <Input
                  label="Venue Transition Buffer (Minutes)"
                  value={settingsForm.min_transition_minutes}
                  onChange={(e) => setSettingsForm({ ...settingsForm, min_transition_minutes: e.target.value })}
                  helperText="Minimum setup buffer between consecutive events at the same venue"
                />
                <Input
                  label="Budget Warning Threshold (%)"
                  value={settingsForm.budget_warning_pct}
                  onChange={(e) => setSettingsForm({ ...settingsForm, budget_warning_pct: e.target.value })}
                  helperText="Triggers proactive budget utilization warnings above this percentage"
                />
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Database & Security Telemetry" subtitle="Live runtime status" />
            <CardBody>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '13px' }}>PostgreSQL Primary Persistence</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Connected via FastAPI + SQLAlchemy Async</div>
                  </div>
                  <span className="badge badge-approved">Active</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '13px' }}>Role-Based Access Control</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Server-enforced JWT + DB Role check</div>
                  </div>
                  <span className="badge badge-approved">Active</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '13px' }}>pgAdmin 4 Inspection Ready</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Relational tables with FKs and constraints</div>
                  </div>
                  <span className="badge badge-approved">Verified</span>
                </div>
              </div>
            </CardBody>
          </Card>
        </div>
      </motion.div>
    );
  }

  return null;
};
