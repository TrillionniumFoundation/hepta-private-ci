// Original Page.Route cases retain a separate mandatory product entry.
// Current CDP cases, browser identity, gateway and deadlines remain unchanged.
import {defineConfig} from '@playwright/test';
import product from './playwright.product.config.mjs';
export default defineConfig({
 ...product,
 testMatch:['robrix-product-status-route.spec.mjs'],
 outputDir:'test-results/product-route-status',
 reporter:[['line'],['json',{outputFile:'test-results/product-route-status-results.json'}]],
});
