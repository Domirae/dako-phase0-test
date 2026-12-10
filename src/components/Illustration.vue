<script setup>
// Drop transparent WebP/PNG files into src/assets/illustrations/ using these names.
// Until a file exists, the slot fallback (current SVG) is shown instead.
const files = import.meta.glob('../assets/illustrations/*.{webp,png}', { eager: true, import: 'default' });

const props = defineProps({
  name: { type: String, required: true },
  width: { type: Number, default: 148 },
  float: { type: Boolean, default: true },
});

const src = files[`../assets/illustrations/${props.name}.webp`]
  || files[`../assets/illustrations/${props.name}.png`]
  || '';
</script>

<template>
  <img
    v-if="src"
    class="illustration"
    :class="{ 'is-floating': float }"
    :src="src"
    :width="width"
    alt=""
    draggable="false"
    decoding="async"
  >
  <slot v-else />
</template>

<style>
.illustration { height: auto; object-fit: contain; user-select: none; }
@media (prefers-reduced-motion: no-preference) {
  .illustration.is-floating { animation: illustration-float 5s ease-in-out infinite; }
  @keyframes illustration-float { 50% { transform: translateY(-6px); } }
}
</style>
