import React from 'react';
import {
  ArrowRight, User, CheckCircle2, XCircle, Clock, Minus,
  Building2, ShieldCheck, MapPin, FileText, AlertTriangle,
} from 'lucide-react';
import { CommitteeNomination, CommitteeAction, CommitteeActionStatus } from '../../types';

interface CommitteeTrackerProps {
  nominations: CommitteeNomination[];
  actions: CommitteeAction[];
  categoryCode?: string | null;
  className?: string;
}

const STATUS_CONFIG: Record<CommitteeActionStatus, { label: string; color: string; bg: string; border: string }> = {
  pending: { label: 'Pending', color: 'text-slate-500', bg: 'bg-slate-100', border: 'border-slate-200' },
  approved: { label: 'Approved', color: 'text-emerald-600', bg: 'bg-emerald-50', border: 'border-emerald-200' },
  rejected: { label: 'Rejected', color: 'text-rose-600', bg: 'bg-rose-50', border: 'border-rose-200' },
  sent_back: { label: 'Sent Back', color: 'text-orange-600', bg: 'bg-orange-50', border: 'border-orange-200' },
  not_applicable: { label: 'N/A', color: 'text-slate-400', bg: 'bg-slate-100', border: 'border-slate-200' },
};

const ICON_MAP: Record<string, React.ElementType> = {
  hod: Building2,
  faculty: User,
  apex_approver: ShieldCheck,
  verifier_sp: MapPin,
  internal_audit: FileText,
};

const DEFAULT_COMMITTEE_FLOW = [
  { serial: 1, role: 'HoD', groupKey: 'hod', label: 'Head of Department' },
  { serial: 2, role: 'PI', groupKey: 'faculty', label: 'Purchase Initiator (PI)' },
  { serial: 3, role: 'Faculty 1', groupKey: 'faculty', label: 'Dept Faculty 1 / Technical Expert' },
  { serial: 4, role: 'Faculty 2', groupKey: 'faculty', label: 'Dept Faculty 2 / Technical Expert' },
  { serial: 5, role: 'Director Nominee', groupKey: 'apex_approver', label: 'Faculty Nominated by Director' },
  { serial: 6, role: 'AR/DR', groupKey: 'verifier_sp', label: 'AR (S&P) / DR (R&C)' },
  { serial: 7, role: 'DR (F&A)', groupKey: 'verifier_sp', label: 'DR (F&A)' },
  { serial: 8, role: 'IA', groupKey: 'internal_audit', label: 'Internal Auditor' },
];

const CATEGORY_MEMBER_COUNT: Record<string, number> = {
  'CAT1-NG': 2,
  'CAT1-GEM': 2,
  'CAT2-NG': 4,
  'CAT2-GEM': 4,
  'CAT3': 7,
  'CAT4': 8,
};

function stepCircleClassName(status: CommitteeActionStatus): string {
  const base = 'w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold shadow-sm border';
  switch (status) {
    case 'approved': return base + ' bg-emerald-500 text-white border-emerald-500';
    case 'rejected': return base + ' bg-rose-500 text-white border-rose-500';
    case 'sent_back': return base + ' bg-orange-500 text-white border-orange-500';
    case 'not_applicable': return base + ' bg-slate-400 text-white border-slate-400';
    default: return base + ' bg-white text-slate-500 border-slate-300';
  }
}

function statusBadgeClassName(status: CommitteeActionStatus): string {
  const cfg = STATUS_CONFIG[status];
  return `px-2 py-1 rounded text-[10px] font-bold text-center whitespace-nowrap ${cfg.bg} ${cfg.border} ${cfg.color}`;
}

function confirmedBadgeClassName(confirmed: boolean): string {
  return confirmed
    ? 'absolute -top-2 -left-2 w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-bold bg-[#1a3a6b] text-white border-[#1a3a6b]'
    : 'absolute -top-2 -left-2 w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-bold bg-slate-200 text-slate-400 border-slate-200';
}

export const CommitteeTracker: React.FC<CommitteeTrackerProps> = ({
  nominations,
  actions,
  categoryCode,
  className,
}) => {
  const expectedCount = categoryCode ? CATEGORY_MEMBER_COUNT[categoryCode] : DEFAULT_COMMITTEE_FLOW.length;

  const actionsByUser: Record<number, CommitteeAction[]> = {};
  actions.forEach((a) => {
    if (!actionsByUser[a.user_id]) actionsByUser[a.user_id] = [];
    actionsByUser[a.user_id].push(a);
  });

  const positions = DEFAULT_COMMITTEE_FLOW.slice(0, expectedCount).map((pos) => {
    const nomination = nominations.find(
      (n) => n.definition?.serial_number === pos.serial && !n.is_replaced
    );
    const userId = nomination?.user_id ?? null;
    const isConfirmed = nomination?.is_confirmed ?? false;
    const isNominated = !!userId;

    let status: CommitteeActionStatus = 'pending';
    let actedAt: string | null = null;
    let actorName: string | null = null;
    let remarks: string | null = null;

    if (userId && actionsByUser[userId]) {
      const userActions = actionsByUser[userId];
      const latest = userActions.sort(
        (a, b) => new Date(b.acted_at).getTime() - new Date(a.acted_at).getTime()
      )[0];
      if (latest) {
        status = latest.action as CommitteeActionStatus;
        actedAt = latest.acted_at;
        actorName = latest.frozen_actor_name || nomination?.user?.name || null;
        remarks = latest.remarks || null;
      }
    } else if (!isNominated) {
      status = 'not_applicable';
    }

    return {
      ...pos,
      nominationId: nomination?.id ?? null,
      userId,
      userName: nomination?.user?.name ?? null,
      userEmail: nomination?.user?.email ?? null,
      isConfirmed,
      isNominated,
      status,
      actedAt,
      actorName,
      remarks,
    };
  });

  const allComplete = positions.every(
    (p) => p.status === 'approved' || p.status === 'rejected' || p.status === 'sent_back' || p.status === 'not_applicable'
  );
  const pendingCount = positions.filter((p) => p.status === 'pending').length;
  const approvedCount = positions.filter((p) => p.status === 'approved').length;

  return (
    <div className={`w-full ${className ?? ''}`}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
        <div className="flex items-center gap-2">
          <ShieldCheck size={16} className="text-[#1a3a6b]" />
          <span className="text-sm font-bold text-slate-700">Technical Committee Approval Tracker</span>
        </div>
        <div className="flex gap-3 text-xs">
          <div className="flex items-center gap-1 px-2 py-1 rounded bg-blue-50 text-blue-700 border border-blue-200">
            <span className="font-bold">{positions.length}</span> Members
          </div>
          <div className={`flex items-center gap-1 px-2 py-1 rounded ${approvedCount > 0 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-500 border border-slate-200'}`}>
            <span className="font-bold">{approvedCount}</span> Approved
          </div>
          <div className={`flex items-center gap-1 px-2 py-1 rounded ${pendingCount > 0 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-emerald-50 text-emerald-700 border border-emerald-200'}`}>
            <span className="font-bold">{pendingCount}</span> Pending
          </div>
        </div>
      </div>

      <div className="relative">
        <div className="absolute left-3 top-6 bottom-6 w-0.5 bg-slate-200" />
        <div className="relative grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-2 py-4">
          {positions.map((pos, idx) => {
            const isLast = idx === positions.length - 1;
            const Icon = ICON_MAP[pos.groupKey] || User;
            return (
              <div key={pos.serial} className="flex flex-col items-center gap-2">
                {!isLast && (
                  <div className="absolute -top-4 left-1/2 -translate-x-1/2 w-0.5 h-4 bg-slate-200" />
                )}
                <div className="relative z-10">
                  <div className={stepCircleClassName(pos.status)}>
                    <Icon size={12} />
                  </div>
                  <span className={confirmedBadgeClassName(pos.isConfirmed)}>
                    {pos.serial}
                  </span>
                </div>
                <div className={statusBadgeClassName(pos.status)} title={`${pos.label} — ${STATUS_CONFIG[pos.status].label}${pos.remarks ? ` (${pos.remarks})` : ''}`}>
                  {STATUS_CONFIG[pos.status].label}
                </div>
                {pos.userName && (
                  <div className="text-[10px] text-slate-500 text-center font-medium leading-tight">
                    {pos.userName}
                  </div>
                )}
                {!pos.isNominated && (
                  <div className="text-[10px] text-slate-400 text-center italic">Not nominated</div>
                )}
                {!pos.isConfirmed && pos.isNominated && (
                  <div className="text-[10px] text-amber-500 text-center font-medium">Awaiting confirmation</div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {pendingCount > 0 && (
        <div className="mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg">
          <div className="flex items-center gap-2 mb-2">
            <AlertTriangle size={14} className="text-amber-600" />
            <span className="text-xs font-bold text-amber-800">Pending Approvals</span>
          </div>
          <ul className="text-xs text-amber-700 space-y-1 list-disc list-inside">
            {positions
              .filter((p) => p.status === 'pending' && p.userName)
              .map((p) => (
                <li key={p.serial} className="flex items-center gap-1">
                  <Clock size={10} className="text-amber-500 shrink-0" />
                  <span>{p.label}</span>
                  <span className="font-bold">{p.userName}</span>
                  {p.isConfirmed ? null : <span className="text-[10px] font-normal">(confirmation pending)</span>}
                </li>
              ))}
            {positions
              .filter((p) => p.status === 'pending' && !p.userName)
              .map((p) => (
                <li key={p.serial} className="flex items-center gap-1">
                  <User size={10} className="text-amber-500 shrink-0" />
                  <span>{p.label}</span>
                  <span className="text-[10px] font-normal">(not nominated)</span>
                </li>
              ))}
          </ul>
        </div>
      )}

      {allComplete && pendingCount === 0 && positions.length > 0 && (
        <div className="mt-4 p-3 bg-emerald-50 border border-emerald-200 rounded-lg">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={14} className="text-emerald-600" />
            <span className="text-xs font-bold text-emerald-800">All committee actions complete</span>
          </div>
        </div>
      )}
    </div>
  );
};