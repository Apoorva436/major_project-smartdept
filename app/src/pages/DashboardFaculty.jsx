import React from 'react';
import { motion } from 'framer-motion';
import {
  Briefcase,
  CheckCircle2,
  Clock,
  Download,
  FileSpreadsheet,
  PlusCircle,
} from 'lucide-react';
import { StatCard } from '../components/ui/StatCard';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Table } from '../components/ui/Table';
import { AreaChartWidget } from '../components/charts/AreaChartWidget';
import { useCommandPalette } from '../contexts/CommandPaletteContext';
import { useAuth } from '../contexts/AuthContext';
import { useDashboard } from '../contexts/DashboardContext';
import { useWorkflow } from '../contexts/WorkflowContext';
import { useSidebar } from '../contexts/SidebarContext';

export const DashboardFaculty = () => {
  const { setIsNewActivityModalOpen } = useCommandPalette();
  const { user } = useAuth();
  const { summary, refreshDashboard } = useDashboard();
  const { requests, approveRequest, rejectRequest } = useWorkflow();
  const { setActiveNav } = useSidebar();

  const stats = summary?.faculty_stats || {
    myActivities: 0,
    pendingStudentRequests: 0,
    weeklyWorkloadHours: 0,
    reportsGenerated: 0,
  };
  const myActivities = summary?.faculty_activities || [];
  const reports = summary?.reports || [];
  const workloadData = (summary?.faculty_workload || []).map((f) => ({
    month: f.name.split(' ').slice(-1)[0],
    hours: f.hours,
  }));

  const pendingReqs = (requests || []).filter((r) => r.status === 'Pending');

  const activityColumns = [
    {
      key: 'title',
      title: 'Activity Title',
      render: (val) => <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>,
    },
    { key: 'date', title: 'Schedule' },
    {
      key: 'participants',
      title: 'Enrollment',
      render: (val) => <span>{val} Participants</span>,
    },
    {
      key: 'budget',
      title: 'Budget',
      render: (val) => <span style={{ fontWeight: 600 }}>{val}</span>,
    },
    {
      key: 'status',
      title: 'Status',
      render: (val) => <Badge status={val}>{val}</Badge>,
    },
    {
      key: 'action',
      title: 'Registrations',
      render: () => (
        <Button
          variant="outline"
          size="xs"
          onClick={(e) => {
            e.stopPropagation();
            setActiveNav('activity-registrations');
          }}
        >
          View Registrations
        </Button>
      ),
    },
  ];

  const handleAction = async (id, act) => {
    if (act === 'approve') await approveRequest(id, 'Verified by Faculty');
    else await rejectRequest(id, 'Returned by Faculty');
    refreshDashboard();
  };

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Faculty Activity Hub</h1>
          <p className="page-subtitle">
            Welcome, {user?.name || 'Faculty'}
            {user?.designation ? ` (${user.designation})` : ''}
            {user?.faculty_id ? ` • ${user.faculty_id}` : ''}
            {' '}• {user?.department || 'Computer Science and Engineering'}
          </p>
        </div>

        <div className="page-actions">
          <Button variant="primary" size="sm" icon={<PlusCircle size={15} />} onClick={() => setIsNewActivityModalOpen(true)}>
            Submit Activity Proposal
          </Button>
          <Button variant="secondary" size="sm" icon={<CheckCircle2 size={15} />} onClick={() => setActiveNav('activity-registrations')}>
            View Registrations
          </Button>
          <Button variant="outline" size="sm" icon={<FileSpreadsheet size={15} />} onClick={() => setActiveNav('attendance')}>
            View Attendance Roll
          </Button>
        </div>
      </div>

      <div className="kpi-grid-4">
        <StatCard
          label="Department Activities"
          value={stats.myActivities}
          subtitle="Persisted in PostgreSQL"
          icon={<Briefcase size={18} color="#4F6EF7" />}
        />
        <StatCard
          label="Pending Approvals"
          value={pendingReqs.length}
          subtitle="Awaiting workflow clearance"
          icon={<CheckCircle2 size={18} color="#F59E0B" />}
        />
        <StatCard
          label="Weekly Workload"
          value={`${stats.weeklyWorkloadHours}h / wk`}
          subtitle="Tracked in faculty table"
          icon={<Clock size={18} color="#8B5CF6" />}
        />
        <StatCard
          label="Reports Available"
          value={stats.reportsGenerated}
          subtitle="NBA / NAAC / NIRF records"
          icon={<FileSpreadsheet size={18} color="#10B981" />}
        />
      </div>

      <div className="dashboard-row-2col">
        <Card>
          <CardHeader
            title="Department Activities & Proposals"
            subtitle="Live records from PostgreSQL"
            action={
              <Button variant="ghost" size="xs" onClick={() => setIsNewActivityModalOpen(true)}>
                + New Proposal
              </Button>
            }
          />
          <CardBody style={{ padding: 0 }}>
            <Table columns={activityColumns} data={myActivities} keyField="id" onRowClick={() => setActiveNav('activities')} />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Faculty Workload Distribution" subtitle="Weekly hours across department coordinators" />
          <CardBody>
            <AreaChartWidget
              data={workloadData}
              xKey="month"
              series={[{ key: 'hours', name: 'Workload Hours', color: '#8B5CF6' }]}
              height={220}
            />
          </CardBody>
        </Card>
      </div>

      <div className="dashboard-row-equal">
        <Card>
          <CardHeader title="Pending Workflow Clearances" subtitle="Live approval requests from PostgreSQL" />
          <CardBody>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {pendingReqs.length === 0 ? (
                <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>All approval requests are cleared!</div>
              ) : (
                pendingReqs.map((req) => (
                  <div
                    key={req.id}
                    style={{
                      padding: '12px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg-surface-hover)',
                      border: '1px solid var(--border-color)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '10px',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{req.title}</div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                        Requested by {req.requester?.name} • ₹{(req.budget || 0).toLocaleString()}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: '6px' }}>
                      <Button variant="danger-ghost" size="xs" onClick={() => handleAction(req.id, 'reject')}>Reject</Button>
                      <Button variant="success" size="xs" onClick={() => handleAction(req.id, 'approve')}>Verify</Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Generated Accreditation Reports" subtitle="Stored in PostgreSQL documents vault" />
          <CardBody>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {reports.map((rep) => (
                <div
                  key={rep.id}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--border-color)',
                    backgroundColor: 'var(--bg-surface-hover)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                  }}
                >
                  <div>
                    <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{rep.title}</div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{rep.code} • {rep.format}</div>
                  </div>
                  <Button variant="ghost" size="xs" icon={<Download size={13} />} onClick={() => setActiveNav('reports')} />
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      </div>
    </motion.div>
  );
};
