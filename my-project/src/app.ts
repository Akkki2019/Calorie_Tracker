import express from 'express';
import { someMiddleware } from './middleware';
import { someRouter } from './routes';

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware configuration
app.use(someMiddleware);

// Routing configuration
app.use('/api', someRouter);

// Start the application
app.listen(PORT, () => {
    console.log(`Server is running on http://localhost:${PORT}`);
});