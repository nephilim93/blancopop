import type { CollectionConfig } from 'payload'

// Top-level nav sections: moda, arte, diseño, tips, entretenimiento, música, diversión, bienestar
export const Sections: CollectionConfig = {
  slug: 'sections',
  admin: { useAsTitle: 'name' },
  fields: [
    { name: 'name', type: 'text', required: true },
    { name: 'slug', type: 'text', required: true, unique: true },
  ],
}
