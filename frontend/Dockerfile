FROM node:20-alpine AS build
WORKDIR /app

COPY package.json ./
RUN npm install

ARG VITE_API_URL=http://localhost:5000
ARG VITE_HLS_URL=http://localhost:8888/annotated/index.m3u8
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_HLS_URL=$VITE_HLS_URL

COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
