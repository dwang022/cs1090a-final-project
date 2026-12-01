/** A log scale from a value domain to a pixel range */
export function logScale(domain: [number, number], range: [number, number]) {
	const [d0, d1] = domain.map(Math.log10);
	const [r0, r1] = range;
	const k = (r1 - r0) / (d1 - d0);
	const scale = (v: number) => r0 + (Math.log10(v) - d0) * k;
	scale.invert = (px: number) => 10 ** (d0 + (px - r0) / k);
	return scale;
}

/** A linear scale from a value domain to a pixel range */
export function linearScale(domain: [number, number], range: [number, number]) {
	const [d0, d1] = domain;
	const [r0, r1] = range;
	const k = d1 === d0 ? 0 : (r1 - r0) / (d1 - d0);
	return (v: number) => r0 + (v - d0) * k;
}

/** Round euro ticks (in thousands) that fall inside a log domain, at most about `max` of them */
export function euroTicks(domain: [number, number], max = 5): number[] {
	const steps = [1, 2, 5];
	const lo = Math.floor(Math.log10(domain[0]));
	const hi = Math.ceil(Math.log10(domain[1]));
	for (const use of [steps, [1, 3], [1]]) {
		const ticks: number[] = [];
		for (let e = lo; e <= hi; e++) {
			for (const s of use) {
				const v = s * 10 ** e;
				if (v >= domain[0] && v <= domain[1]) ticks.push(v);
			}
		}
		if (ticks.length <= max) return ticks;
	}
	const decades: number[] = [];
	for (let e = lo; e <= hi; e++) {
		const v = 10 ** e;
		if (v >= domain[0] && v <= domain[1]) decades.push(v);
	}
	const every = Math.ceil(decades.length / max);
	return decades.filter((_, i) => i % every === 0);
}

/** Pad a log domain by a factor on both sides */
export function padLog(lo: number, hi: number, factor = 1.4): [number, number] {
	return [lo / factor, hi * factor];
}

let next = 0;
/** A unique id for SVG clip paths and gradients */
export function uid(prefix: string): string {
	next += 1;
	return `${prefix}-${next}`;
}
