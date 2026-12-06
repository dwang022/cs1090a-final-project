export type Currency = 'EUR' | 'USD';

// ECB reference rate published 3 December 2026.
export const USD_PER_EUR = 1.0827;
export const currency = $state<{ code: Currency }>({ code: 'EUR' });

export function setCurrency(code: Currency) {
	currency.code = code;
	if (typeof localStorage !== 'undefined') localStorage.setItem('scout-lab-currency', code);
}

