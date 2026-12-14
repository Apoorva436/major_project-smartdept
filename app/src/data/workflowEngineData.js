// src/data/workflowEngineData.js - Pure Workflow Rule Evaluation Helper
// All workflow rules and approval requests are persisted in PostgreSQL via /workflow APIs.

export const evaluateWorkflow = (activity, rules = []) => {
  const triggeredRules = [];
  const approversSet = new Set(['Faculty Coordinator', 'Head of Department (HOD)']);
  const riskFactors = [];
  let calculatedRisk = 'Low';

  const activeRules = (rules || []).filter((r) => r.enabled);

  const budget = parseFloat(activity?.budget || activity?.estimatedBudget || 0);
  const hasExternalSpeaker = Boolean(activity?.hasExternalSpeaker);
  const isExternalVenue = Boolean(
    activity?.isExternalVenue ||
      (activity?.venue && activity.venue.toLowerCase().includes('off-campus'))
  );
  const isIndustrialVisit =
    activity?.category === 'Industrial Visit' || activity?.type === 'Industrial Visit';

  activeRules.forEach((rule) => {
    let triggered = false;

    if (rule.conditionType === 'budget_lte' && budget <= (rule.threshold || 0)) {
      triggered = true;
    } else if (rule.conditionType === 'budget_gt' && budget > (rule.threshold || 0)) {
      triggered = true;
      riskFactors.push(`Budget (₹${budget.toLocaleString()}) exceeds the ₹${(rule.threshold || 0).toLocaleString()} threshold.`);
      if (calculatedRisk !== 'Critical') calculatedRisk = 'High';
    } else if (rule.conditionType === 'boolean_flag') {
      if (rule.flagField === 'hasExternalSpeaker' && hasExternalSpeaker) {
        triggered = true;
        riskFactors.push('External keynote speaker protocol requires institutional administration clearance.');
        if (calculatedRisk === 'Low') calculatedRisk = 'Medium';
      } else if (rule.flagField === 'isExternalVenue' && isExternalVenue) {
        triggered = true;
        riskFactors.push('External/off-campus venue requires security & liability clearance.');
        if (calculatedRisk === 'Low') calculatedRisk = 'Medium';
      }
    } else if (rule.conditionType === 'activity_type' && isIndustrialVisit) {
      triggered = true;
      riskFactors.push('Industrial Visit requires college fleet bus charter and student safety approval.');
      calculatedRisk = 'High';
    }

    if (triggered) {
      triggeredRules.push(rule);
      (rule.requiredApprovers || []).forEach((appr) => approversSet.add(appr));
    }
  });

  const standardOrder = [
    'Faculty Coordinator',
    'Head of Department (HOD)',
    'Transport & Safety Officer',
    'Principal / Admin',
    'Finance & Accounts',
  ];

  const sortedApprovers = standardOrder.filter((appr) => approversSet.has(appr));

  return {
    requiredApprovers: sortedApprovers,
    riskLevel: calculatedRisk,
    triggeredRules,
    riskFactors: riskFactors.length > 0 ? riskFactors : ['Standard department operational risk.'],
  };
};
