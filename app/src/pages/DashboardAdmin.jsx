import React from 'react';
import { motion } from 'framer-motion';
import {
  Users,
  Server,
  Building,
  HardDrive,
  RefreshCw,
  Sliders,
  FileText,
} from 'lucide-react';
import { StatCard } from '../components/ui/StatCard';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Table } from '../components/ui/Table';
import { DonutChartWidget } from '../components/charts/DonutChartWidget';
import { BarChartWidget } from '../components/charts/BarChartWidget';
import { AdminWorkflowConfigurator } from '../components/workflow/AdminWorkflowConfigurator';
import { useDashboard } from '../contexts/DashboardContext';
import { useSidebar } from '../contexts/SidebarContext';

export const DashboardAdmin = () => {
  const { summary, refreshDashboard } = useDashboard();
  const { setActiveNav } = useSidebar();

  const stats = summary?.admin_stats || {
    totalUsers: 0,
    registeredAuthUsers: 0,
    totalStudents: 0,
    totalFaculty: 0,
    totalDepartments: 0,
    totalResources: 0,
    systemStatus: 'Connected (PostgreSQL 18)',
  };

  const auditLogs = summary?.audit_logs || [];
  const resources = summary?.resources || [];
  const departments = summary?.departments || [];

  const auditColumns = [
    {
      key: 'user',
      title: 'Actor / User',
      render: (val, row) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>IP: {row.ip}</div>
        </div>
      ),
    },
    {
      key: 'action',
      title: 'Action Performed',
      render: (val, row) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>{row.details}</div>
        </div>
      ),
    },
    { key: 'time', title: 'Timestamp' },
    {
      key: 'status',
      title: 'Status',
      render: (val) => <Badge status={val}>{val}</Badge>,
    },
  ];

  const resourceTypeCounts = resources.reduce((acc, r) => {
    acc[r.type] = (acc[r.type] || 0) + 1;
    return acc;
  }, {});
  const colors = ['#4F6EF7', '#10B981', '#8B5CF6', '#F59E0B', '#06B6D4'];
  const resourceData = Object.entries(resourceTypeCounts).map(([name, value], i) => ({
    name,
    value,
    color: colors[i % colors.length],
  }));

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Enterprise System Administration</h1>
          <p className="page-subtitle">
            SmartDept Core Platform • Database: {stats.systemStatus}
          </p>
        </div>

        <div className="page-actions">
          <Button variant="primary" size="sm" icon={<Users size={15} />} onClick={() => setActiveNav('activity-registrations')}>
            Activity Registrations
          </Button>
          <Button variant="secondary" size="sm" icon={<Sliders size={15} />} onClick={() => setActiveNav('system-configuration')}>
            Manage Policies
          </Button>
          <Button variant="outline" size="sm" icon={<RefreshCw size={15} />} onClick={refreshDashboard}>
            Sync PostgreSQL
          </Button>
        </div>
      </div>

      <div className="kpi-grid-4">
        <StatCard
          label="Total People & Accounts"
          value={stats.totalUsers}
          subtitle={`${stats.registeredAuthUsers} auth logins • ${stats.totalStudents} students`}
          icon={<Users size={18} color="#4F6EF7" />}
        />
        <StatCard
          label="Departments"
          value={stats.totalDepartments}
          subtitle="Active in PostgreSQL"
          icon={<Building size={18} color="#8B5CF6" />}
        />
        <StatCard
          label="Managed Resources"
          value={stats.totalResources}
          subtitle="Labs, Halls & Facilities"
          icon={<HardDrive size={18} color="#10B981" />}
        />
        <StatCard
          label="PostgreSQL Status"
          value="Online"
          subtitle="pgAdmin 4 Ready (smartdept_db)"
          icon={<Server size={18} color="#06B6D4" />}
        />
      </div>

      <div className="dashboard-row-2col">
        <Card>
          <CardHeader title="Department Overview" subtitle="Students & Activities per Department" action={<Badge status="approved">Live DB</Badge>} />
          <CardBody>
            <BarChartWidget
              data={departments.map((d) => ({ dept: d.code, students: d.student_count, activities: d.activity_count }))}
              xKey="dept"
              bars={[
                { key: 'students', name: 'Students', color: '#4F6EF7' },
                { key: 'activities', name: 'Activities', color: '#10B981' },
              ]}
              height={250}
            />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Resource Allocation Pool" subtitle={`${resources.length} institutional assets in PostgreSQL`} />
          <CardBody>
            <DonutChartWidget
              data={resourceData}
              dataKey="value"
              nameKey="name"
              centerLabel={`${resources.length} Assets`}
              centerSub="PostgreSQL"
              height={220}
            />
          </CardBody>
        </Card>
      </div>

      <div style={{ marginBottom: 'var(--space-5)' }}>
        <Card>
          <CardHeader
            title="Immutable Security & Audit Trail"
            subtitle="Live PostgreSQL audit_logs entries"
            action={
              <Button variant="ghost" size="xs" icon={<FileText size={13} />} onClick={() => setActiveNav('audit-logs')}>
                View Full Log
              </Button>
            }
          />
          <CardBody style={{ padding: 0 }}>
            <Table columns={auditColumns} data={auditLogs} keyField="id" emptyMessage="No audit logs yet." />
          </CardBody>
        </Card>
      </div>

      <div style={{ marginTop: 'var(--space-6)' }}>
        <AdminWorkflowConfigurator />
      </div>
    </motion.div>
  );
};
