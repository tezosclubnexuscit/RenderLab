import React, { useState, useMemo, useEffect, useRef } from 'react';
import { X, Search, CheckCircle2, List } from 'lucide-react';
import { ChallengeListItem, Difficulty } from '../types';
import { getChallengeCategory } from './ChallengeBrowser';
import { useTheme } from '../context/ThemeContext';
import { marioSound } from '../services/soundService';

interface WorkspaceProblemDrawerProps {
  isOpen: boolean;
  onClose: (restoreFocus?: boolean) => void;
  challenges: ChallengeListItem[];
  currentChallengeId: string;
  onSelectChallenge: (id: string) => void;
}

const DIFFICULTY_BADGE: Record<Difficulty, { label: string; className: string }> = {
  easy: {
    label: 'W1',
    className: 'bg-[#00a800] text-white border-black',
  },
  medium: {
    label: 'W2',
    className: 'bg-[#fc9838] text-black border-black',
  },
  hard: {
    label: 'BOSS',
    className: 'bg-[#e52521] text-white border-black',
  },
};

export const WorkspaceProblemDrawer: React.FC<WorkspaceProblemDrawerProps> = ({
  isOpen,
  onClose,
  challenges,
  currentChallengeId,
  onSelectChallenge,
}) => {
  const { theme } = useTheme();
  const isLight = theme === 'light';
  const isUnderground = theme === 'mario-underground';
  const isCastle = theme === 'mario-castle';
  const isDark = theme === 'dark';

  const [search, setSearch] = useState('');
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const activeItemRef = useRef<HTMLButtonElement>(null);

  const trimmedSearch = search.trim();
  const showMinSearchHint = trimmedSearch.length > 0 && trimmedSearch.length < 3;

  const filteredChallenges = useMemo(() => {
    if (trimmedSearch.length < 3) return challenges;
    const q = trimmedSearch.toLowerCase();
    return challenges.filter((c) => {
      const matchTitle = c.title.toLowerCase().includes(q);
      const matchDesc = c.description.toLowerCase().includes(q);
      const matchTopic = c.topics.some((t) => t.toLowerCase().includes(q));
      return matchTitle || matchDesc || matchTopic;
    });
  }, [challenges, trimmedSearch]);

  const solvedCount = useMemo(
    () => challenges.reduce((acc, c) => acc + (c.is_solved ? 1 : 0), 0),
    [challenges],
  );

  // Escape dismissal & focus management when drawer opens
  useEffect(() => {
    if (!isOpen) return;

    closeButtonRef.current?.focus();
    const scrollTimer = window.setTimeout(() => {
      activeItemRef.current?.scrollIntoView({ block: 'nearest' });
    }, 50);

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose(true);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.clearTimeout(scrollTimer);
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  const handleSelect = (id: string) => {
    marioSound.playPipe();
    if (id !== currentChallengeId) {
      onSelectChallenge(id);
    }
    onClose(false);
  };

  // Theme-matched surfaces
  const panelClass = isLight
    ? 'bg-white text-slate-900 border-r-4 border-black shadow-[6px_0_0_rgba(0,0,0,0.3)]'
    : isUnderground
    ? 'bg-[#080c1c] text-slate-100 border-r-4 border-[#2038ec] shadow-[6px_0_0_#050710]'
    : isCastle
    ? 'bg-[#120404] text-amber-100 border-r-4 border-[#d82800] shadow-[6px_0_0_#080202]'
    : isDark
    ? 'bg-[#0d1320] text-slate-100 border-r-4 border-slate-700 shadow-[6px_0_0_rgba(0,0,0,0.65)]'
    : 'bg-[#0a0a0a] text-white border-r-4 border-[#fcb400] shadow-[6px_0_0_rgba(0,0,0,0.65)]';

  const headerClass = isLight
    ? 'bg-slate-100 border-b-2 border-black'
    : isUnderground
    ? 'bg-[#050710] border-b-2 border-[#2038ec]'
    : isCastle
    ? 'bg-[#080202] border-b-2 border-[#d82800]'
    : isDark
    ? 'bg-black border-b-2 border-slate-700'
    : 'bg-black border-b-2 border-[#fcb400]';

  const inputClass = isLight
    ? 'bg-white border-2 border-black text-black placeholder:text-slate-500'
    : isUnderground
    ? 'bg-[#0b0f20] border-2 border-[#2038ec] text-slate-100 placeholder:text-slate-500'
    : isCastle
    ? 'bg-[#1c0a0a] border-2 border-[#d82800] text-amber-100 placeholder:text-amber-300/50'
    : isDark
    ? 'bg-[#0b0f17] border-2 border-slate-700 text-white placeholder:text-slate-500'
    : 'bg-[#111726] border-2 border-white text-white placeholder:text-slate-400';

  const focusRingClass = isLight
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0050d0] focus-visible:ring-offset-1'
    : isUnderground
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#5c94fc] focus-visible:ring-offset-1 focus-visible:ring-offset-[#050710]'
    : isCastle
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#fcd800] focus-visible:ring-offset-1 focus-visible:ring-offset-[#080202]'
    : 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#fcd800] focus-visible:ring-offset-1 focus-visible:ring-offset-black';

  const activeRowClass = isCastle
    ? 'bg-[#d82800] text-white border-2 border-black shadow-[3px_3px_0px_#000]'
    : isUnderground
    ? 'bg-[#2038ec] text-white border-2 border-black shadow-[3px_3px_0px_#000]'
    : isLight
    ? 'bg-[#0050d0] text-white border-2 border-black shadow-[3px_3px_0px_#000]'
    : 'bg-[#fcd800] text-black border-2 border-black shadow-[3px_3px_0px_#000]';

  const inactiveRowClass = isLight
    ? 'bg-slate-50 text-slate-900 border-2 border-black hover:bg-slate-100'
    : isUnderground
    ? 'bg-[#12182b] text-slate-100 border-2 border-[#2038ec]/70 hover:bg-[#1a2240] hover:border-[#5c94fc]'
    : isCastle
    ? 'bg-[#1c0a0a] text-amber-100 border-2 border-[#d82800]/70 hover:bg-[#2c1212] hover:border-[#fc9838]'
    : isDark
    ? 'bg-[#111726] text-slate-100 border-2 border-slate-700 hover:bg-[#1b2438] hover:border-slate-500'
    : 'bg-[#111726] text-white border-2 border-slate-600 hover:bg-[#1b2438] hover:border-[#fcd800]';

  return (
    <div
      id="workspace-problem-drawer"
      aria-hidden={!isOpen}
      className={`fixed top-16 inset-x-0 bottom-0 z-30 flex transition-opacity duration-200 ${
        isOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
      }`}
    >
      {/* Slide-out Problem List Panel */}
      <aside
        role="dialog"
        aria-modal="true"
        aria-label="Problem list"
        className={`relative z-10 w-full max-w-[360px] h-full flex flex-col transition-transform duration-200 ease-out ${panelClass} ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Drawer Header */}
        <div className={`p-3 space-y-2.5 shrink-0 ${headerClass}`}>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <List className={`w-4 h-4 shrink-0 ${isLight ? 'text-[#0050d0]' : isCastle ? 'text-amber-300' : isUnderground ? 'text-[#5c94fc]' : 'text-[#fcd800]'}`} aria-hidden="true" />
              <div className="min-w-0">
                <h2 className="font-arcade text-xs leading-tight truncate">
                  STAGE SELECT
                </h2>
                <p className={`font-pixel text-xs leading-tight mt-0.5 ${isLight ? 'text-slate-600' : isCastle ? 'text-amber-200/80' : 'text-slate-400'}`}>
                  {solvedCount} / {challenges.length} CLEARED
                </p>
              </div>
            </div>

            <button
              ref={closeButtonRef}
              type="button"
              tabIndex={isOpen ? 0 : -1}
              onClick={() => onClose(true)}
              aria-label="Close problem list"
              className={`mario-btn p-1.5 cursor-pointer ${focusRingClass} ${
                isLight
                  ? 'bg-white text-slate-900 hover:bg-slate-200'
                  : isUnderground
                  ? 'bg-[#12182b] text-slate-100 border-[#2038ec] hover:bg-[#1a2240]'
                  : isCastle
                  ? 'bg-[#1c0a0a] text-amber-100 border-[#d82800] hover:bg-[#2c1212]'
                  : 'bg-slate-800 text-white hover:bg-slate-700'
              }`}
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          {/* Search Bar (reuses 3-trimmed-character threshold) */}
          <div>
            <div className="relative w-full">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" aria-hidden="true" />
              <input
                type="text"
                tabIndex={isOpen ? 0 : -1}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search stages (min 3 chars)..."
                aria-label="Search problems in workspace"
                className={`w-full pl-8 pr-8 py-1.5 text-xs font-pixel font-bold focus:outline-none ${focusRingClass} ${inputClass}`}
              />
              {search.length > 0 && (
                <button
                  type="button"
                  tabIndex={isOpen ? 0 : -1}
                  aria-label="Clear problem search"
                  onClick={() => setSearch('')}
                  className={`absolute right-2 top-1/2 -translate-y-1/2 p-0.5 cursor-pointer ${focusRingClass} ${
                    isCastle
                      ? 'text-amber-300/80 hover:text-amber-100'
                      : isLight
                      ? 'text-slate-500 hover:text-black'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <X className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
            <p
              aria-live="polite"
              className={`mt-1 h-4 leading-4 text-[10px] font-pixel ${
                showMinSearchHint ? 'opacity-100' : 'invisible pointer-events-none'
              } ${
                isCastle
                  ? 'text-amber-300'
                  : isUnderground || isDark
                  ? 'text-slate-300'
                  : isLight
                  ? 'text-amber-700'
                  : 'text-[#fcd800]'
              }`}
            >
              Type at least 3 characters to search
            </p>
          </div>
        </div>

        {/* Scrollable Problem List */}
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {filteredChallenges.length === 0 ? (
            <div
              className={`text-center py-8 px-4 border-2 ${
                isLight
                  ? 'bg-slate-50 border-black text-slate-800'
                  : isUnderground
                  ? 'bg-[#12182b] border-[#2038ec] text-slate-200'
                  : isCastle
                  ? 'bg-[#1c0a0a] border-[#d82800] text-amber-200'
                  : 'bg-[#111726] border-slate-700 text-slate-200'
              }`}
            >
              <p className="font-arcade text-[10px] leading-relaxed">
                NO STAGES MATCH YOUR SEARCH!
              </p>
            </div>
          ) : (
            filteredChallenges.map((item) => {
              const isCurrent = item.id === currentChallengeId;
              const badge = DIFFICULTY_BADGE[item.difficulty];
              const category = getChallengeCategory(item).toUpperCase();
              const isDarkOnActive = isCurrent && !isCastle && !isUnderground && !isLight;

              return (
                <button
                  key={item.id}
                  ref={isCurrent ? activeItemRef : undefined}
                  type="button"
                  tabIndex={isOpen ? 0 : -1}
                  aria-current={isCurrent ? 'true' : undefined}
                  onClick={() => handleSelect(item.id)}
                  className={`mario-btn w-full p-2.5 text-left flex flex-col gap-1.5 cursor-pointer ${focusRingClass} ${
                    isCurrent ? activeRowClass : inactiveRowClass
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-arcade text-[10px] leading-snug break-words min-w-0">
                      {item.title}
                    </span>
                    {item.is_solved && (
                      <CheckCircle2
                        className={`w-4 h-4 shrink-0 ${
                          isCurrent
                            ? isDarkOnActive
                              ? 'text-[#008000]'
                              : 'text-[#86efac]'
                            : isLight
                            ? 'text-[#008000]'
                            : 'text-[#00d800]'
                        }`}
                        aria-label="Solved"
                      />
                    )}
                  </div>

                  <div className="flex items-center flex-wrap gap-1.5">
                    <span className={`font-arcade text-[8px] px-1.5 py-0.5 border ${badge.className}`}>
                      {badge.label}
                    </span>
                    <span
                      className={`font-arcade text-[8px] px-1.5 py-0.5 border ${
                        isCurrent
                          ? isDarkOnActive
                            ? 'bg-black text-white border-black'
                            : 'bg-black/30 text-white border-white/60'
                          : isLight
                          ? 'bg-white text-slate-700 border-slate-400'
                          : isUnderground
                          ? 'bg-[#050710] text-[#5c94fc] border-[#2038ec]/60'
                          : isCastle
                          ? 'bg-[#080202] text-amber-300 border-[#d82800]/60'
                          : 'bg-black text-slate-300 border-slate-600'
                      }`}
                    >
                      {category}
                    </span>
                    <span
                      className={`font-pixel text-[11px] ml-auto ${
                        isCurrent
                          ? isDarkOnActive
                            ? 'text-black/80'
                            : 'text-white/90'
                          : isLight
                          ? 'text-slate-600'
                          : 'text-slate-400'
                      }`}
                    >
                      {item.estimated_minutes}m
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </aside>

      {/* Backdrop — clicking outside closes the drawer */}
      <button
        type="button"
        tabIndex={-1}
        aria-label="Dismiss problem list backdrop"
        onClick={() => onClose(true)}
        className="flex-1 h-full bg-black/55 cursor-pointer"
      />
    </div>
  );
};
