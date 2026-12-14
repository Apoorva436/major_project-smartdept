import React from 'react';
import { motion } from 'framer-motion';
import {
  Award,
  Calendar,
  CheckCircle,
  Download,
  FileCheck,
  GraduationCap,
  Sparkles,
  MapPin,
} from 'lucide-react';
import { StatCard } from '../components/ui/StatCard';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Table } from '../components/ui/Table';
import { DonutChartWidget } from '../components/charts/DonutChartWidget';
import { useSidebar } from '../contexts/SidebarContext';
import { useAuth } from '../contexts/AuthContext';
import { useDashboard } from '../contexts/DashboardContext';

export const DashboardStudent = () => {
  const { setActiveNav } = useSidebar();
  const { user } = useAuth();
  const { summary, loading } = useDashboard();

  const stats = summary?.student_stats || {
    name: user?.name || 'Student',
    usn: user?.usn_or_employee_id || '—',
    academicYear: 'CSE',
    department: user?.department || 'Computer Science and Engineering',
    activityPoints: 0,
    pointsRequired: 400,
    certificatesEarned: 0,
    attendancePercentage: 0,
    upcomingEventsCount: 0,
  };

  const registeredActivities = summary?.student_activities || [];
  const certificates = summary?.student_certificates || [];
  const notifications = summary?.notifications || [];

  const activityColumns = [
    {
      key: 'name',
      title: 'Activity',
      render: (val, row) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            <MapPin size={10} style={{ display: 'inline', marginRight: '2px' }} /> {row.venue}
          </div>
        </div>
      ),
    },
    { key: 'date', title: 'Date' },
    {
      key: 'points',
      title: 'Activity Points',
      render: (val) => (
        <span style={{ fontWeight: 600, color: 'var(--color-brand-primary)' }}>+{val} pts</span>
      ),
    },
    {
      key: 'status',
      title: 'Status',
      render: (val) => <Badge status={val}>{val}</Badge>,
    },
  ];

  const attPct = Number(stats.attendancePercentage || 0);
  const attendanceData = [
    { name: 'Attended', value: attPct, color: '#10B981' },
    { name: 'Absent', value: Math.max(0, Number((100 - attPct).toFixed(1))), color: '#CBD5E1' },
  ];

  const pctQuota = Math.min(100, Math.round((stats.activityPoints / (stats.pointsRequired || 400)) * 100));

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Student Activity Portal</h1>
          <p className="page-subtitle">
            Welcome back, {stats.name} • {stats.academicYear} {stats.department} (ID: {stats.usn})
          </p>
        </div>

        <div className="page-actions">
          <Button variant="primary" size="sm" icon={<GraduationCap size={15} />} onClick={() => setActiveNav('explore-activities')}>
            Explore Activities
          </Button>
          <Button variant="secondary" size="sm" icon={<CheckCircle size={15} />} onClick={() => setActiveNav('my-registrations')}>
            My Registrations
          </Button>
          <Button variant="outline" size="sm" icon={<Award size={15} />} onClick={() => setActiveNav('documents')}>
            My Transcript
          </Button>
        </div>
      </div>

      <div className="kpi-grid-4">
        <StatCard
          label="Activity Points"
          value={`${stats.activityPoints} / ${stats.pointsRequired}`}
          subtitle={`${pctQuota}% of graduation quota completed`}
          icon={<Sparkles size={18} color="#8B5CF6" />}
        />

        <StatCard
          label="Certificates Earned"
          value={stats.certificatesEarned}
          subtitle="Verified on PostgreSQL Ledger"
          icon={<Award size={18} color="#4F6EF7" />}
        />

        <StatCard
          label="Overall Attendance"
          value={`${attPct}%`}
          subtitle="Calculated from PostgreSQL attendance logs"
          icon={<CheckCircle size={18} color="#10B981" />}
        />

        <StatCard
          label="Active Department Events"
          value={stats.upcomingEventsCount}
          subtitle={loading ? 'Syncing with DB...' : 'Live PostgreSQL count'}
          icon={<Calendar size={18} color="#F59E0B" />}
        />
      </div>

      <div className="dashboard-row-2col">
        <Card>
          <CardHeader
            title="Department Activities & Events"
            subtitle="Live activity catalog fetched from PostgreSQL"
            action={<Badge status="ongoing">PostgreSQL Live</Badge>}
          />
          <CardBody style={{ padding: 0 }}>
            <Table columns={activityColumns} data={registeredActivities} keyField="id" emptyMessage="No activities found." />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Department Attendance" subtitle="Aggregated across recorded sessions" />
          <CardBody>
            <DonutChartWidget
              data={attendanceData}
              dataKey="value"
              nameKey="name"
              centerLabel={`${attPct}%`}
              centerSub="Overall Attendance"
              height={220}
            />
          </CardBody>
        </Card>
      </div>

      <div className="dashboard-row-3col">
        <Card>
          <CardHeader title="Issued Certificates" subtitle="Stored in PostgreSQL certificates vault" />
          <CardBody>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {certificates.length === 0 ? (
                <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>No certificates issued yet.</div>
              ) : (
                certificates.map((cert) => (
                  <div
                    key={cert.id}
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
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <FileCheck size={18} color="#10B981" />
                      <div>
                        <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>{cert.title}</div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          {cert.credentialId} • {cert.issuedDate}
                        </div>
                      </div>
                    </div>

                    <Button
                      variant="ghost"
                      size="xs"
                      icon={<Download size={13} />}
                      onClick={() => setActiveNav('activities')}
                    />
                  </div>
                ))
              )}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Student Notices" subtitle="Live notifications from PostgreSQL" />
          <CardBody>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {notifications.slice(0, 4).map((n) => (
                <div
                  key={n.id}
                  style={{
                    padding: '10px',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: 'var(--bg-surface-hover)',
                    border: '1px solid var(--border-color-subtle)',
                  }}
                >
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '2px' }}>{n.title}</div>
                  <div style={{ fontSize: '11px', color: 'var(--text-secondary)', lineHeight: 1.4 }}>{n.desc || n.message}</div>
                  <div style={{ fontSize: '10px', color: 'var(--text-muted)', marginTop: '4px' }}>{n.time}</div>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Upcoming Schedule" subtitle="Scheduled & ongoing department activities" />
          <CardBody>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {registeredActivities.slice(0, 3).map((act) => (
                <div
                  key={act.id}
                  onClick={() => setActiveNav('activities')}
                  style={{
                    cursor: 'pointer',
                    padding: '10px',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: 'var(--bg-surface-hover)',
                    border: '1px solid var(--border-color)',
                  }}
                >
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>{act.name}</div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                    {act.date} • {act.venue}
                  </div>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      </div>
    </motion.div>
  );
};
