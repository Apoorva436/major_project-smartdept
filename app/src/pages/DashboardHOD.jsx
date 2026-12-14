import React from 'react';
import { motion } from 'framer-motion';
import {
  Activity,
  CheckCircle2,
  Calendar as CalendarIcon,
  Wallet,
  GraduationCap,
  Users,
  PlusCircle,
  FileText,
  Clock,
  Sparkles,
  ArrowRight,
  AlertTriangle,
  Check,
  X,
} from 'lucide-react';
import { StatCard } from '../components/ui/StatCard';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Table } from '../components/ui/Table';
import { Timeline } from '../components/ui/Timeline';
import { AreaChartWidget } from '../components/charts/AreaChartWidget';
import { BarChartWidget } from '../components/charts/BarChartWidget';
import { useCommandPalette } from '../contexts/CommandPaletteContext';
import { useAuth } from '../contexts/AuthContext';
import { useDashboard } from '../contexts/DashboardContext';
import { useWorkflow } from '../contexts/WorkflowContext';
import { useSidebar } from '../contexts/SidebarContext';

export const DashboardHOD = () => {
  const { setIsNewActivityModalOpen } = useCommandPalette();
  const { user } = useAuth();
  const { summary, refreshDashboard } = useDashboard();
  const { requests, approveRequest, rejectRequest } = useWorkflow();
  const { setActiveNav } = useSidebar();

  const stats = summary?.hod_stats || {
    totalActivities: 0,
    pendingApprovals: 0,
    upcomingEvents: 0,
    budgetUtilization: 0,
    budgetSpent: '₹0',
    budgetTotal: '₹0',
    studentParticipation: 0,
    facultyWorkload: 0,
    facultyAverageHours: 0,
  };

  const monthlyTrend = summary?.monthly_trend || [];
  const budgetByCat = summary?.budget_by_category || [];
  const upcomingActivities = summary?.upcoming_activities || [];
  const facultyWorkload = (summary?.faculty_workload || []).slice(0, 8);
  const studentParticipation = summary?.student_participation_by_dept || [];
  const recentTimeline = summary?.recent_timeline || [];
  const aiInsights = summary?.ai_insights || [];

  const pendingApprovals = (requests || []).filter((r) => r.status === 'Pending');

  const handleApprove = async (id) => {
    await approveRequest(id, 'Approved by HOD');
    refreshDashboard();
  };

  const handleReject = async (id) => {
    await rejectRequest(id, 'Declined by HOD');
    refreshDashboard();
  };

  const activityColumns = [
    {
      key: 'title',
      title: 'Activity Name',
      render: (val, row) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            {row.department} • Lead: {row.leadFaculty}
          </div>
        </div>
      ),
    },
    {
      key: 'date',
      title: 'Date & Venue',
      render: (val, row) => (
        <div>
          <div style={{ fontSize: '13px', color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{row.venue}</div>
        </div>
      ),
    },
    {
      key: 'participants',
      title: 'Participants',
      render: (val) => <span style={{ fontWeight: 500 }}>{val} attendees</span>,
    },
    {
      key: 'status',
      title: 'Status',
      render: (val) => <Badge status={val}>{val}</Badge>,
    },
  ];

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Head of Department Dashboard</h1>
          <p className="page-subtitle">
            Welcome back, {user?.name || 'HOD'} • {user?.department || 'Computer Science & Engineering'} Overview
          </p>
        </div>

        <div className="page-actions">
          <Button variant="primary" size="sm" icon={<PlusCircle size={15} />} onClick={() => setIsNewActivityModalOpen(true)}>
            Create Activity
          </Button>
          <Button variant="secondary" size="sm" icon={<CheckCircle2 size={15} />} onClick={() => setActiveNav('approvals')}>
            Approval Queue
          </Button>
          <Button variant="secondary" size="sm" icon={<Users size={15} />} onClick={() => setActiveNav('activity-registrations')}>
            Activity Registrations
          </Button>
          <Button variant="secondary" size="sm" icon={<FileText size={15} />} onClick={() => setActiveNav('reports')}>
            Generate Report
          </Button>
          <Button variant="secondary" size="sm" icon={<CalendarIcon size={15} />} onClick={() => setActiveNav('calendar')}>
            Department Calendar
          </Button>
        </div>
      </div>

      <div className="kpi-grid-6">
        <StatCard label="Total Activities" value={stats.totalActivities} subtitle="PostgreSQL activities table" icon={<Activity size={18} />} />
        <StatCard label="Pending Approvals" value={pendingApprovals.length} subtitle="Active workflow queue" icon={<CheckCircle2 size={18} color="#F59E0B" />} />
        <StatCard label="Active / Scheduled" value={stats.upcomingEvents} subtitle="Ongoing or scheduled" icon={<CalendarIcon size={18} color="#6366F1" />} />
        <StatCard label="Budget Utilization" value={`${stats.budgetUtilization}%`} subtitle={`${stats.budgetSpent} of ${stats.budgetTotal}`} icon={<Wallet size={18} color="#10B981" />} />
        <StatCard label="Student Participation" value={Number(stats.studentParticipation || 0).toLocaleString()} subtitle="Across departments" icon={<GraduationCap size={18} color="#06B6D4" />} />
        <StatCard label="Faculty Roster" value={`${stats.facultyWorkload} Active`} subtitle={`Avg ${stats.facultyAverageHours} hrs/week`} icon={<Users size={18} color="#8B5CF6" />} />
      </div>

      <div style={{ marginBottom: 'var(--space-5)' }}>
        <Card className="ai-insights-card">
          <CardHeader
            title={
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Sparkles size={18} color="#8B5CF6" />
                <span>Department Insights & Telemetry</span>
                <span className="badge badge-primary">Live PostgreSQL</span>
              </div>
            }
            subtitle="Computed directly from smartdept_db tables"
          />
          <CardBody>
            {aiInsights.length === 0 ? (
              <div style={{ padding: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <CheckCircle2 size={18} color="#10B981" />
                  <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                    All clear — zero active operational conflicts detected in PostgreSQL.
                  </span>
                </div>
                <Button variant="outline" size="xs" onClick={() => setActiveNav('ai-insights')}>
                  Open Conflict Engine
                </Button>
              </div>
            ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '12px' }}>
              {aiInsights.map((insight) => (
                <div key={insight.id} className="ai-insight-item">
                  <div
                    className="ai-insight-icon"
                    style={{
                      backgroundColor:
                        insight.type === 'positive'
                          ? 'rgba(16, 185, 129, 0.15)'
                          : insight.type === 'warning'
                          ? 'rgba(245, 158, 11, 0.15)'
                          : insight.type === 'critical'
                          ? 'rgba(239, 68, 68, 0.15)'
                          : 'rgba(79, 110, 247, 0.15)',
                      color:
                        insight.type === 'positive'
                          ? '#10B981'
                          : insight.type === 'warning'
                          ? '#F59E0B'
                          : insight.type === 'critical'
                          ? '#EF4444'
                          : '#4F6EF7',
                    }}
                  >
                    {insight.type === 'positive' && <Sparkles size={15} />}
                    {insight.type === 'warning' && <AlertTriangle size={15} />}
                    {insight.type === 'critical' && <Clock size={15} />}
                    {insight.type === 'info' && <Wallet size={15} />}
                  </div>

                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '3px' }}>{insight.title}</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.4, marginBottom: '6px' }}>{insight.message}</div>
                    <button
                      type="button"
                      style={{ background: 'transparent', fontSize: '11px', fontWeight: 600, color: 'var(--color-brand-primary)', display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer', padding: 0 }}
                      onClick={() => setActiveNav('ai-insights')}
                    >
                      <span>{insight.action}</span>
                      <ArrowRight size={11} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
            )}
          </CardBody>
        </Card>
      </div>

      <div className="dashboard-row-2col">
        <Card>
          <CardHeader title="Activity Trend" subtitle="Activities scheduled by month" action={<Badge status="ongoing">Live Sync</Badge>} />
          <CardBody>
            <AreaChartWidget
              data={monthlyTrend}
              xKey="month"
              series={[
                { key: 'activities', name: 'Total Activities', color: '#4F6EF7' },
                { key: 'approved', name: 'Approved & Conducted', color: '#10B981' },
              ]}
              height={260}
            />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Budget Utilization by Category" subtitle="Sanctioned vs Spent (PostgreSQL)" />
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
      </div>

      <div className="dashboard-row-2col">
        <Card>
          <CardHeader
            title="Department Activities"
            subtitle="Live list from PostgreSQL"
            action={<Button variant="ghost" size="xs" onClick={() => setIsNewActivityModalOpen(true)}>+ New</Button>}
          />
          <CardBody style={{ padding: 0 }}>
            <Table columns={activityColumns} data={upcomingActivities} keyField="id" onRowClick={() => setActiveNav('activities')} />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title={`Pending Approvals (${pendingApprovals.length})`} subtitle="Live actions persist to approval_history" />
          <CardBody>
            {pendingApprovals.length === 0 ? (
              <div className="state-container" style={{ padding: '24px 0' }}>
                <CheckCircle2 size={32} color="#10B981" />
                <div style={{ fontWeight: 600, marginTop: '8px' }}>All caught up!</div>
                <p className="state-description">Zero pending requests in PostgreSQL approval queue.</p>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {pendingApprovals.map((req) => (
                  <div
                    key={req.id}
                    style={{
                      padding: '12px',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border-color)',
                      backgroundColor: 'var(--bg-surface-hover)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '8px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                      <div>
                        <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{req.title}</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          By {req.requester?.name} • {req.requester?.department}
                        </div>
                      </div>
                      <span style={{ fontSize: '13px', fontWeight: 700, color: 'var(--color-brand-primary)' }}>
                        ₹{(req.budget || 0).toLocaleString()}
                      </span>
                    </div>

                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '4px' }}>
                      <span className="badge badge-pending">{req.category}</span>
                      <div style={{ display: 'flex', gap: '6px' }}>
                        <Button variant="danger-ghost" size="xs" icon={<X size={12} />} onClick={() => handleReject(req.id)}>Reject</Button>
                        <Button variant="success" size="xs" icon={<Check size={12} />} onClick={() => handleApprove(req.id)}>Approve</Button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      <div className="dashboard-row-3col">
        <Card>
          <CardHeader title="Faculty Workload" subtitle="Active faculty hours from DB" />
          <CardBody>
            <BarChartWidget
              data={facultyWorkload}
              xKey="name"
              layout="vertical"
              bars={[{ key: 'hours', name: 'Weekly Hours', color: '#8B5CF6' }]}
              height={240}
            />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Student Participation" subtitle="By department" />
          <CardBody>
            <BarChartWidget
              data={studentParticipation}
              xKey="department"
              layout="vertical"
              bars={[{ key: 'count', name: 'Students', color: '#06B6D4' }]}
              height={240}
            />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Recent Activity Timeline" subtitle="Latest PostgreSQL milestones" />
          <CardBody style={{ overflowY: 'auto', maxHeight: '280px' }}>
            <Timeline items={recentTimeline} />
          </CardBody>
        </Card>
      </div>
    </motion.div>
  );
};
