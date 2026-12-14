/**
 * SMARTDEPT Frontend - API Client
 * Centralises all backend calls with JWT injection against PostgreSQL-backed FastAPI endpoints.
 * Never sends the role — always trusts what the server returns.
 */
const BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001';

async function apiRequest(path, options = {}) {
  const token = localStorage.getItem('smartdept_token');

  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: 'Network error' }));
    const error = new Error(errorData.detail || 'An error occurred');
    error.status = response.status;
    error.code = response.headers.get('X-Error-Code');
    error.cooldown = response.headers.get('X-Cooldown-Remaining');
    throw error;
  }

  if (response.status === 204) return null;
  return response.json();
}

async function apiUpload(path, formData) {
  const token = localStorage.getItem('smartdept_token');
  const response = await fetch(`${BASE_URL}${path}`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: 'Upload error' }));
    const error = new Error(errorData.detail || 'Upload failed');
    error.status = response.status;
    throw error;
  }
  return response.json();
}

async function downloadBinaryWithAuth(path, filename) {
  const token = localStorage.getItem('smartdept_token');
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: 'Download failed' }));
    throw new Error(err.detail || 'Download failed');
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// ── Auth API ──────────────────────────────────────────────

export const authApi = {
  requestOtp: (email) =>
    apiRequest('/auth/request-otp', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),

  verifyOtp: (email, otp) =>
    apiRequest('/auth/verify-otp', {
      method: 'POST',
      body: JSON.stringify({ email, otp }),
    }),

  getMe: () => apiRequest('/auth/me'),

  logout: () =>
    apiRequest('/auth/logout', { method: 'POST' }).catch(() => null),
};

// ── Users API (Admin only) ────────────────────────────────

export const usersApi = {
  list: () => apiRequest('/users/'),
  create: (data) =>
    apiRequest('/users/', { method: 'POST', body: JSON.stringify(data) }),
  update: (id, data) =>
    apiRequest(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
};

// ── Activities API ────────────────────────────────────────

export const activitiesApi = {
  list: () => apiRequest('/activities/'),
  get: (id) => apiRequest(`/activities/${id}`),
  create: (data) =>
    apiRequest('/activities/', { method: 'POST', body: JSON.stringify(data) }),
  getEvent: (activityId, eventId) =>
    apiRequest(`/activities/${activityId}/events/${eventId}`),
  update: (id, data) =>
    apiRequest(`/activities/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  addMilestone: (activityId, data) =>
    apiRequest(`/activities/${activityId}/milestones`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  addBudgetItem: (activityId, data) =>
    apiRequest(`/activities/${activityId}/budget-items`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  addDocument: (activityId, data) =>
    apiRequest(`/activities/${activityId}/documents`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  addFeedback: (activityId, data) =>
    apiRequest(`/activities/${activityId}/feedback`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  toggleAttendance: (activityId, participantId) =>
    apiRequest(`/activities/${activityId}/participants/${participantId}/attendance`, {
      method: 'PATCH',
    }),
  registerParticipant: (activityId, data) =>
    apiRequest(`/activities/${activityId}/register`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  seedDeepavali: () =>
    apiRequest('/activities/seed-deepavali', { method: 'POST' }),
};

// ── Workflow & Approvals API ──────────────────────────────

export const workflowApi = {
  listRules: () => apiRequest('/workflow/rules'),
  createRule: (data) =>
    apiRequest('/workflow/rules', { method: 'POST', body: JSON.stringify(data) }),
  updateRule: (id, data) =>
    apiRequest(`/workflow/rules/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteRule: (id) =>
    apiRequest(`/workflow/rules/${id}`, { method: 'DELETE' }),
  resetRules: () =>
    apiRequest('/workflow/rules/reset', { method: 'POST' }),
  listRequests: () => apiRequest('/workflow/requests'),
  actionRequest: (id, action, comments = '') =>
    apiRequest(`/workflow/requests/${id}/action`, {
      method: 'POST',
      body: JSON.stringify({ action, comments }),
    }),
};

// ── Dashboard & Directory API ─────────────────────────────

export const dashboardApi = {
  getSummary: () => apiRequest('/dashboard/summary'),
  getDirectory: () => apiRequest('/dashboard/directory'),
  createResource: (data) =>
    apiRequest('/dashboard/resources', { method: 'POST', body: JSON.stringify(data) }),
  createDocument: (data) =>
    apiRequest('/dashboard/documents', { method: 'POST', body: JSON.stringify(data) }),
  markNotificationsRead: () =>
    apiRequest('/dashboard/notifications/read-all', { method: 'PATCH' }),
  updateSettings: (data) =>
    apiRequest('/dashboard/settings', { method: 'PUT', body: JSON.stringify(data) }),
  createDepartment: (data) =>
    apiRequest('/dashboard/departments', { method: 'POST', body: JSON.stringify(data) }),
  updateResource: (id, data) =>
    apiRequest(`/dashboard/resources/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  updateFaculty: (id, data) =>
    apiRequest(`/dashboard/faculty/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  listAllocations: (activityId) =>
    apiRequest(`/activities/${activityId}/allocations`),
  allocateResource: (activityId, data) =>
    apiRequest(`/activities/${activityId}/allocations`, { method: 'POST', body: JSON.stringify(data) }),
  deleteAllocation: (activityId, allocationId) =>
    apiRequest(`/activities/${activityId}/allocations/${allocationId}`, { method: 'DELETE' }),
};

// ── AI Insights & Conflict Detection API ──────────────────

export const insightsApi = {
  getOverview: () => apiRequest('/api/insights/overview'),
  listConflicts: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.category && params.category !== 'ALL') qs.set('category', params.category);
    if (params.severity && params.severity !== 'ALL') qs.set('severity', params.severity);
    if (params.status && params.status !== 'ALL') qs.set('status', params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest(`/api/insights/conflicts${suffix}`);
  },
  getConflict: (id) => apiRequest(`/api/insights/conflicts/${id}`),
  runScan: () => apiRequest('/api/insights/scan', { method: 'POST' }),
  updateStatus: (id, status, notes = null) =>
    apiRequest(`/api/insights/conflicts/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, notes }),
    }),
};

// ── Centralized Notifications API ─────────────────────────

export const notificationsApi = {
  list: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.unreadOnly) qs.set('unread_only', 'true');
    if (params.category && params.category !== 'ALL') qs.set('category', params.category);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest(`/api/notifications${suffix}`);
  },
  getUnreadCount: () => apiRequest('/api/notifications/unread-count'),
  markRead: (id) =>
    apiRequest(`/api/notifications/${id}/read`, { method: 'PATCH' }),
  markAllRead: () =>
    apiRequest('/api/notifications/read-all', { method: 'PATCH' }),
};

// ── Student-Only Activity Registration API ────────────────

export const studentApi = {
  getProfile: () => apiRequest('/api/student/profile'),
  listActivities: (includeClosed = true) =>
    apiRequest(`/api/student/activities?include_closed=${includeClosed}`),
  getActivity: (id) => apiRequest(`/api/student/activities/${id}`),
  register: (id) =>
    apiRequest(`/api/student/activities/${id}/register`, { method: 'POST' }),
  cancelRegistration: (id) =>
    apiRequest(`/api/student/activities/${id}/register`, { method: 'DELETE' }),
  myRegistrations: () => apiRequest('/api/student/my-registrations'),
};

// ── Role-Based Registration Monitoring API (Faculty/HOD/Admin) ──

async function downloadCsvWithAuth(path, filename) {
  const token = localStorage.getItem('smartdept_token');
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: 'Export failed' }));
    throw new Error(err.detail || 'CSV export failed');
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const registrationsApi = {
  getSummary: (departmentId = null) => {
    const qs = departmentId && departmentId !== 'ALL' ? `?department_id=${encodeURIComponent(departmentId)}` : '';
    return apiRequest(`/api/registrations/summary${qs}`);
  },
  listActivities: ({ departmentId = null, status = 'ALL', search = '' } = {}) => {
    const qs = new URLSearchParams();
    if (departmentId && departmentId !== 'ALL') qs.set('department_id', departmentId);
    if (status && status !== 'ALL') qs.set('status', status);
    if (search && search.trim()) qs.set('search', search.trim());
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest(`/api/registrations/activities${suffix}`);
  },
  getParticipants: (activityId, { status = 'ALL', search = '', academicYear = 'ALL', page = 1, pageSize = 25 } = {}) => {
    const qs = new URLSearchParams();
    if (status && status !== 'ALL') qs.set('status', status);
    if (search && search.trim()) qs.set('search', search.trim());
    if (academicYear && academicYear !== 'ALL') qs.set('academic_year', academicYear);
    qs.set('page', String(page));
    qs.set('page_size', String(pageSize));
    return apiRequest(`/api/registrations/activities/${activityId}/participants?${qs.toString()}`);
  },
  downloadParticipantsCsv: (activityId, { status = 'ALL', search = '' } = {}) => {
    const qs = new URLSearchParams();
    if (status && status !== 'ALL') qs.set('status', status);
    if (search && search.trim()) qs.set('search', search.trim());
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return downloadCsvWithAuth(`/api/registrations/activities/${activityId}/export${suffix}`, `registrations_${activityId}.csv`);
  },
  downloadSummaryCsv: ({ departmentId = null, status = 'ALL' } = {}) => {
    const qs = new URLSearchParams();
    if (departmentId && departmentId !== 'ALL') qs.set('department_id', departmentId);
    if (status && status !== 'ALL') qs.set('status', status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return downloadCsvWithAuth(`/api/registrations/export-summary${suffix}`, 'registration_summary.csv');
  },
};

// ── Admin Directory & Dynamic Email Mapping API ───────────

export const directoryAccountsApi = {
  list: ({ search = '', filterType = 'ALL' } = {}) => {
    const qs = new URLSearchParams();
    if (search && search.trim()) qs.set('search', search.trim());
    if (filterType && filterType !== 'ALL') qs.set('filter_type', filterType);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest(`/users/directory-accounts${suffix}`);
  },
  updateStudent: (studentId, data) =>
    apiRequest(`/users/directory-accounts/student/${studentId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  updateFaculty: (facultyId, data) =>
    apiRequest(`/users/directory-accounts/faculty/${facultyId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  importCsv: (file, dryRun = true) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiUpload(`/users/directory-accounts/import-csv?dry_run=${dryRun}`, fd);
  },
};

// ── Event Documentation, Extraction & Intelligent Reports ─

export const eventDocsApi = {
  saveManualDetails: (activityId, data) =>
    apiRequest(`/api/event-docs/activities/${activityId}/manual-details`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  addManualParticipants: (activityId, participants) =>
    apiRequest(`/api/event-docs/activities/${activityId}/manual-participants`, {
      method: 'POST',
      body: JSON.stringify({ participants }),
    }),
  saveAttendanceSummary: (activityId, data) =>
    apiRequest(`/api/event-docs/activities/${activityId}/attendance-summary`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  listDocuments: (activityId) =>
    apiRequest(`/api/event-docs/activities/${activityId}/documents`),
  uploadDocument: (activityId, file, category = 'Supporting', caption = '') => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('category', category);
    if (caption) fd.append('caption', caption);
    return apiUpload(`/api/event-docs/activities/${activityId}/upload`, fd);
  },
  patchDocument: (activityId, docId, data) =>
    apiRequest(`/api/event-docs/activities/${activityId}/documents/${docId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  downloadDocument: (activityId, docId, filename) =>
    downloadBinaryWithAuth(`/api/event-docs/activities/${activityId}/documents/${docId}/download`, filename),
  fetchPhotoBlobUrl: async (activityId, docId) => {
    const token = localStorage.getItem('smartdept_token');
    const resp = await fetch(`${BASE_URL}/api/event-docs/activities/${activityId}/documents/${docId}/download?inline=true`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!resp.ok) return null;
    const blob = await resp.blob();
    return URL.createObjectURL(blob);
  },
  getExtraction: (activityId, docId) =>
    apiRequest(`/api/event-docs/activities/${activityId}/extractions/${docId}`),
  decideExtraction: (activityId, docId, payload) =>
    apiRequest(`/api/event-docs/activities/${activityId}/extractions/${docId}/approve`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getReportPreview: (activityId, reportType = 'Complete Event Report') =>
    apiRequest(`/api/event-docs/activities/${activityId}/report-preview?report_type=${encodeURIComponent(reportType)}`),
  listReports: (activityId) =>
    apiRequest(`/api/event-docs/activities/${activityId}/reports`),
  generateReport: (activityId, payload) =>
    apiRequest(`/api/event-docs/activities/${activityId}/reports/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  downloadReport: (activityId, reportId, reportCode) =>
    downloadBinaryWithAuth(`/api/event-docs/activities/${activityId}/reports/${reportId}/download`, `${reportCode || 'Event_Report'}.pdf`),
};
