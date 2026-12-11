import type {Item, Layout} from './Video';

// Keep every appearance on its requested timestamp. Collisions are reported;
// never conceal them by delaying a product relative to the voiceover.
export const assignLanes = (items: Item[], layout: Layout) => {
  const busyUntil = [0, 0];
  const assignments: Record<number, number> = {};
  const conflicts: string[] = [];
  const duration = layout.popInSeconds + layout.holdSeconds + layout.flySeconds;
  const ordered = items.map((item,index)=>({item,index})).sort((a,b)=>a.item.at-b.item.at || a.index-b.index);
  for (const {item,index} of ordered) {
    const free = busyUntil.findIndex(t => t <= item.at + 1e-7);
    const lane = item.lane === undefined ? (free >= 0 ? free : (busyUntil[0] <= busyUntil[1] ? 0 : 1)) : item.lane;
    if (busyUntil[lane] > item.at + 1e-7) conflicts.push(`${item.name}: lane ${lane} overlaps until ${busyUntil[lane].toFixed(2)}s`);
    assignments[index] = lane;
    busyUntil[lane] = Math.max(busyUntil[lane], item.at + duration);
  }
  return {assignments,conflicts};
};
